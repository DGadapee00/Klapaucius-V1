"""Needs-review flags: an edit flags every item linked directly to it."""
from django.utils import timezone

from . import models as m
from .context import current


def _fmt(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return "—" if value in (None, "") else str(value)


def flag(target_ref, source_ref, entry, message):
    existing = m.ReviewFlag.objects.filter(target_ref=target_ref, source_ref=source_ref, cleared_at=None).first()
    if existing:
        existing.message, existing.change_entry = message, entry
        existing.save()
        return existing
    return m.ReviewFlag.objects.create(target_ref=target_ref, source_ref=source_ref, change_entry=entry, message=message)


def on_change(item, old, diff, entry):
    from .links import neighbours

    if current().suppress_ripple or old is None or isinstance(item, m.Subsystem):
        return []
    significant = [f for f in diff if f in item.SIGNIFICANT_FIELDS or f == "deleted"]
    if not significant:
        return []
    parts = []
    for name in significant:
        label = item._meta.get_field(name).verbose_name
        before, after = diff[name]
        parts.append("deleted" if name == "deleted" else f"{label} changed {_fmt(before)} → {_fmt(after)}")
    message = f"{item.code} {', '.join(parts)}"
    return [flag(ref, item.ref, entry, message) for ref in sorted(neighbours(item.ref))]


def clear_flag(review_flag, note=""):
    review_flag.cleared_at = timezone.now()
    review_flag.cleared_by = current().operator
    review_flag.clear_note = note
    review_flag.save()


def open_flags(ref=None):
    qs = m.ReviewFlag.objects.filter(cleared_at=None)
    return qs.filter(target_ref=ref) if ref else qs
