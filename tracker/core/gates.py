"""Review gates: check what a review would freeze, then freeze it and record a baseline."""
import copy
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction

from . import models as m
from .context import change_context, current
from .control import SRR_REQUIREMENT_TYPES
from .ripple import open_flags
from .rules import parent_codes, requirement_warnings

FREEZABLE = ("SRR", "PDR", "CDR")


@dataclass(frozen=True)
class Blocker:
    key: str
    ref: str
    message: str
    severity: str  # "blocker" or "warning"
    waivable: bool = True  # False: the freeze itself can't proceed until it is fixed


class GateBlocked(Exception):
    def __init__(self, blockers):
        self.blockers = blockers
        super().__init__(f"{len(blockers)} gate item(s) not resolved or waived")


def items_frozen_by(review):
    if review == "SRR":
        return list(m.Requirement.objects.filter(type__in=SRR_REQUIREMENT_TYPES)) + list(m.MissionItem.objects.all())
    if review == "PDR":
        return (list(m.Interface.objects.all()) + list(m.Subsystem.objects.filter(is_flight=True))
                + list(m.PowerLoad.objects.all()) + list(m.ModePhase.objects.all())
                + list(m.DataSource.objects.all()) + list(m.Parameter.objects.exclude(group="threshold")))
    if review == "CDR":
        return list(m.Requirement.objects.all())
    raise ValueError(f"{review} has nothing to freeze in the app; mark its milestone Done instead.")


def _b(ref, message, severity, waivable=True):
    return Blocker(f"{ref}|{message}", ref, message, severity, waivable)


def _would_fail_freeze(item, review):
    """Validation errors the item would raise once frozen (e.g. leaving Draft without a method)."""
    probe = copy.copy(item)
    if isinstance(probe, m.Requirement) and probe.status == "Draft":
        probe.status = "Frozen"
    try:
        probe.full_clean(validate_unique=False, validate_constraints=False)
    except ValidationError as exc:
        return [(field, msg) for field, msgs in exc.message_dict.items() for msg in msgs
                if field != "verification_method"]
    return []


def gate_check(review):
    found = []
    for item in items_frozen_by(review):
        ref = item.ref
        if isinstance(item, m.Requirement) and item.type != "Objective":
            if not parent_codes(item):
                found.append(_b(ref, "has no parent", "blocker"))
            if not item.verification_method:
                found.append(_b(ref, "has no verification method (must be fixed: a requirement can't leave "
                                     "Draft without one)", "blocker", waivable=False))
        if isinstance(item, m.Requirement):
            found += [_b(ref, w, "warning") for w in requirement_warnings(item)]
        if isinstance(item, m.Interface):
            if item.status != "Agreed":
                found.append(_b(ref, f"is {item.status}, not Agreed", "blocker"))
            if not item.owner_from_id or not item.owner_to_id:
                found.append(_b(ref, "is missing an owner", "blocker"))
            if not item.icd_link:
                found.append(_b(ref, "has no ICD link", "warning"))
        for field, msg in _would_fail_freeze(item, review):
            label = "" if field == "__all__" else f"{field}: "
            found.append(_b(ref, f"fails validation — {label}{msg} (must be fixed)", "blocker", waivable=False))
        flags = open_flags(ref).count()
        if flags:
            found.append(_b(ref, f"has {flags} open needs-review flag(s)", "blocker"))
    return found


def _snapshot(items):
    return {item.ref: {f.name: item._value_for_log(f) for f in item.logged_fields()} for item in items}


def _set(item, **fields):
    changed = False
    for k, v in fields.items():
        if getattr(item, k) != v:
            setattr(item, k, v)
            changed = True
    if changed:
        item.save(action="state")


@transaction.atomic
def freeze(review, waivers):
    if review not in FREEZABLE:
        raise ValueError(f"{review} has nothing to freeze in the app; mark its milestone Done instead.")
    if m.Baseline.objects.filter(review=review).exists():
        raise ValueError(f"{review} is already frozen.")
    unwaived = [b for b in gate_check(review) if not b.waivable or not (waivers.get(b.key) or "").strip()]
    if unwaived:
        raise GateBlocked(unwaived)
    with change_context(reason=f"Freeze for {review}", suppress_ripple=True):
        items = items_frozen_by(review)
        for item in items:
            if isinstance(item, m.Requirement):
                fields = {"status": "Frozen"} if item.status == "Draft" else {}
                if review == "CDR":
                    fields["verification_frozen"] = True
                _set(item, **fields)
            elif isinstance(item, m.Subsystem):
                _set(item, allocation_frozen=True)
            elif hasattr(item, "frozen"):
                _set(item, frozen=True)
        items = [type(i).objects.get(pk=i.pk) for i in items]
        if review == "PDR":
            items += list(m.Risk.objects.all())
        milestone = m.Milestone.objects.filter(review=review).first()
        if milestone:
            _set(milestone, status="Done")
        baseline = m.Baseline.objects.create(review=review, operator=current().operator,
                                             snapshot=_snapshot(items), waivers=dict(waivers))
        m.ChangeEntry.objects.create(
            operator=current().operator, action="freeze",
            ref=milestone.ref if milestone else f"baseline:{review}",
            changes={"baseline": [None, review]}, reason=f"Freeze for {review}",
        )
    return baseline


def baseline_diff(baseline, item):
    before = baseline.snapshot.get(item.ref)
    if before is None:
        return {}
    out = {}
    for f in item.logged_fields():
        now = item._value_for_log(f)
        if f.name in before and before[f.name] != now:
            out[f.name] = (before[f.name], now)
    return out
