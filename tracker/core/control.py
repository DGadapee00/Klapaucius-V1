"""Change control: freezes, change requests, sign-offs and interface agreement (SE playbook)."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import models as m
from .context import change_context, current
from .registry import parse_ref, resolve

SRR_REQUIREMENT_TYPES = ("Objective", "Mission", "Functional", "Performance")
BROAD_KINDS = {"interface", "parameter", "powerload", "modephase", "datasource", "subsystem"}


def _has_baseline(review):
    return m.Baseline.objects.filter(review=review).exists()


def category_frozen(model_cls, instance):
    """True when a review has frozen the category a new item of this kind would join."""
    if model_cls is m.Requirement:
        return _has_baseline("CDR") or (_has_baseline("SRR") and instance.type in SRR_REQUIREMENT_TYPES)
    if model_cls is m.MissionItem:
        return _has_baseline("SRR")
    if model_cls in (m.Interface, m.PowerLoad, m.ModePhase, m.DataSource):
        return _has_baseline("PDR")
    if model_cls is m.Parameter:
        return instance.group != "threshold" and _has_baseline("PDR")
    if model_cls is m.Subsystem:
        return bool(instance.is_flight) and _has_baseline("PDR")
    return False


def edit_allowed(item):
    cr = current().change_request
    if cr is None:
        return False
    return m.ChangeRequest.objects.filter(pk=cr.pk, state="Approved").exists() and item.ref in (cr.affected_refs or [])


def _log_cr(cr, action_note):
    ctx = current()
    m.ChangeEntry.objects.create(operator=ctx.operator, ref=cr.ref, action="state",
                                 changes={"state": [None, action_note]}, reason=ctx.reason, change_request=cr)


def create_cr(title, reason, refs):
    numbers = [int(c.split("-")[1]) for c in m.ChangeRequest.objects.values_list("code", flat=True)]
    code = f"CR-{(max(numbers) + 1 if numbers else 1):03d}"
    cr = m.ChangeRequest.objects.create(code=code, title=title, reason=reason, affected_refs=list(refs))
    _log_cr(cr, "Draft")
    return cr


def _lead_of(subsystem_name):
    sub = m.Subsystem.all_objects.filter(name=subsystem_name).select_related("lead").first()
    return sub.lead.name if sub and sub.lead else None


def required_roles(cr):
    """Budget or interface changes: Systems lead + every touched subsystem's lead.
    Anything else: the owner of each affected item."""
    from .links import neighbours

    broad = False
    touched, owners = set(), set()
    for ref in cr.affected_refs:
        try:
            kind, code = parse_ref(ref)
        except ValueError:
            continue
        broad = broad or kind in BROAD_KINDS
        item = resolve(ref)
        if item is None:
            if kind == "requirement":
                sub = m.Requirement(code=code).subsystem_name()
                touched.add(sub)
                owners.add(_lead_of(sub))
            continue
        touched.add(item.subsystem_name())
        if isinstance(item, m.Interface):
            touched.add(item.to_subsystem.name)
        for other in neighbours(ref):
            other_item = resolve(other)
            if other_item is not None:
                touched.add(other_item.subsystem_name())
        owners.add(item.owner_role_name())
    if broad:
        roles = {"Systems lead"} | {_lead_of(s) for s in touched if s}
    else:
        roles = owners
    return {r for r in roles if r}


def submit(cr):
    if cr.state != "Draft":
        raise ValidationError(f"{cr.code} is {cr.state}; only a Draft can be submitted.")
    if not cr.affected_refs:
        raise ValidationError("List at least one affected item.")
    cr.required_roles = sorted(required_roles(cr))
    cr.state, cr.submitted_at = "Submitted", timezone.now()
    cr.save()
    _log_cr(cr, "Submitted")


def _set_interface_status(cr, from_status, to_status, reason):
    with change_context(change_request=cr, reason=reason):
        for ref in cr.affected_refs:
            item = resolve(ref)
            if isinstance(item, m.Interface) and item.status == from_status:
                item.status = to_status
                item.save(action="state")


@transaction.atomic
def sign(cr, role_name, person, decision, comment=""):
    cr.refresh_from_db()
    if cr.state != "Submitted":
        raise ValidationError(f"{cr.code} is {cr.state}; sign-offs are taken only while Submitted.")
    if role_name not in cr.required_roles:
        raise ValidationError(f"{role_name} isn't a required sign-off for {cr.code} ({', '.join(cr.required_roles)}).")
    if decision not in ("Approve", "Reject"):
        raise ValidationError("Decision is Approve or Reject.")
    role = m.Role.all_objects.get(name=role_name)
    signoff = m.SignOff.objects.create(change_request=cr, role=role, person=person, decision=decision, comment=comment)
    if decision == "Reject":
        cr.state, cr.decided_at = "Rejected", timezone.now()
        cr.save()
        _log_cr(cr, f"Rejected by {role_name}")
        return signoff
    approved = set(cr.signoffs.filter(decision="Approve").values_list("role__name", flat=True))
    if set(cr.required_roles) <= approved:
        cr.state, cr.decided_at = "Approved", timezone.now()
        cr.save()
        _log_cr(cr, "Approved")
        _set_interface_status(cr, "Agreed", "Changed", f"{cr.code} approved")
    return signoff


def _relock(item):
    """Put an item back under the freeze its category is in (the same states freeze() sets)."""
    cls = type(item)
    fields = {}
    if isinstance(item, m.Requirement):
        if item.status == "Draft" and category_frozen(cls, item):
            fields["status"] = "Frozen"
        if _has_baseline("CDR") and not item.verification_frozen:
            fields["verification_frozen"] = True
    elif isinstance(item, m.Subsystem):
        if category_frozen(cls, item) and not item.allocation_frozen:
            fields["allocation_frozen"] = True
    elif hasattr(item, "frozen") and category_frozen(cls, item) and not item.frozen:
        fields["frozen"] = True
    if fields:
        for name, value in fields.items():
            setattr(item, name, value)
        item.save(action="state")


@transaction.atomic
def implement(cr):
    cr.refresh_from_db()
    if cr.state != "Approved":
        raise ValidationError(f"{cr.code} is {cr.state}; only an Approved change request can be implemented.")
    _set_interface_status(cr, "Changed", "Agreed", f"{cr.code} implemented")
    with change_context(change_request=cr, reason=f"{cr.code} implemented"):
        for ref in cr.affected_refs:
            item = resolve(ref)
            if item is not None:
                _relock(item)
    cr.state, cr.implemented_at = "Implemented", timezone.now()
    cr.save()
    _log_cr(cr, "Implemented")


@transaction.atomic
def agree_interface(iface, signoffs):
    """Both owner roles sign; the interface becomes Agreed (frozen)."""
    if iface.status != "Open":
        raise ValidationError(f"{iface.code} is {iface.status}; only an Open interface can be agreed.")
    roles = {role for role, _person in signoffs}
    needed = {iface.owner_from.name, iface.owner_to.name}
    if not needed <= roles:
        raise ValidationError(f"{iface.code} needs sign-off from {', '.join(sorted(needed - roles))}.")
    for role, person in signoffs:
        if not person.strip():
            raise ValidationError(f"Enter the name of the person signing for {role}.")
        m.SignOff.objects.create(interface=iface, role=m.Role.all_objects.get(name=role), person=person, decision="Approve")
    iface.status = "Agreed"
    iface.save(action="state")
