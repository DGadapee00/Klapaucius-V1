"""Links between tracked items: stored (hand-made) and derived from fields."""
from dataclasses import dataclass

from django.core.exceptions import ValidationError

from . import models as m
from .context import current
from .registry import resolve

STORED_KINDS = [k for k, _ in m.tracking.LINK_KINDS]


@dataclass(frozen=True)
class LinkView:
    kind: str
    other_ref: str
    direction: str  # "upstream" when the item is the link's source
    stored: bool
    link_id: int | None


def derived_links(item):
    """(kind, source_ref, target_ref) implied by the item's own fields."""
    from .rules import parent_codes

    out = []
    if isinstance(item, m.Requirement):
        out += [("traced_from", item.ref, f"requirement:{c}") for c in parent_codes(item)]
    elif isinstance(item, (m.Part, m.Risk)):
        out.append(("in_subsystem", item.ref, item.subsystem.ref))
    elif isinstance(item, m.Interface):
        out.append(("in_subsystem", item.ref, item.from_subsystem.ref))
        if item.to_subsystem_id != item.from_subsystem_id:
            out.append(("in_subsystem", item.ref, item.to_subsystem.ref))
    elif isinstance(item, m.Parameter) and item.source_part_id:
        out.append(("source_of", item.ref, item.source_part.ref))
    elif isinstance(item, m.Evidence):
        out.append(("verifies", item.ref, item.requirement.ref))
    return out


def _items_deriving_to(item):
    """Live items whose derived links point at this item."""
    from .rules import parent_codes

    if isinstance(item, m.Requirement):
        children = [r for r in m.Requirement.objects.exclude(pk=item.pk) if item.code in parent_codes(r)]
        return children + list(item.evidence.filter(deleted=False))
    if isinstance(item, m.Subsystem):
        return (list(m.Part.objects.filter(subsystem=item)) + list(m.Risk.objects.filter(subsystem=item))
                + list(m.Interface.objects.filter(from_subsystem=item))
                + list(m.Interface.objects.filter(to_subsystem=item).exclude(from_subsystem=item)))
    if isinstance(item, m.Part):
        return list(m.Parameter.objects.filter(source_part=item))
    return []


def all_links(ref):
    item = resolve(ref, include_deleted=True)
    views = []
    for link in m.Link.objects.filter(source_ref=ref):
        views.append(LinkView(link.kind, link.target_ref, "upstream", True, link.id))
    for link in m.Link.objects.filter(target_ref=ref):
        views.append(LinkView(link.kind, link.source_ref, "downstream", True, link.id))
    if item is not None:
        for kind, _src, target in derived_links(item):
            views.append(LinkView(kind, target, "upstream", False, None))
        for other in _items_deriving_to(item):
            for kind, src, target in derived_links(other):
                if target == ref:
                    views.append(LinkView(kind, src, "downstream", False, None))
    return views


def neighbours(ref):
    return {v.other_ref for v in all_links(ref) if v.other_ref != ref and resolve(v.other_ref) is not None}


def _log_link(action, link):
    ctx = current()
    entry = m.ChangeEntry.objects.create(
        operator=ctx.operator, ref=link.source_ref, action=action,
        changes={"link": [None, str(link)] if action == "link" else [str(link), None]}, reason=ctx.reason,
        **({"change_request": ctx.change_request} if ctx.change_request is not None else {}),
    )
    if not ctx.suppress_ripple:
        from .ripple import flag

        verb = "added" if action == "link" else "removed"
        msg = f"Link {verb}: {link}"
        flag(link.target_ref, link.source_ref, entry, msg)
        flag(link.source_ref, link.target_ref, entry, msg)
    return entry


def add_link(kind, source_ref, target_ref, note=""):
    if kind not in STORED_KINDS:
        raise ValidationError(f"Unknown link kind: {kind}")
    for ref in (source_ref, target_ref):
        if resolve(ref) is None:
            raise ValidationError(f"No such item: {ref}")
    if source_ref == target_ref:
        raise ValidationError("An item can't link to itself.")
    if m.Link.objects.filter(kind=kind, source_ref=source_ref, target_ref=target_ref).exists():
        raise ValidationError(f"That link already exists: {source_ref} {kind} {target_ref}")
    link = m.Link.objects.create(kind=kind, source_ref=source_ref, target_ref=target_ref, note=note)
    _log_link("link", link)
    return link


def remove_link(link):
    _log_link("unlink", link)
    link.delete()
