"""The shared base for every tracked item."""
import datetime

from django.core.exceptions import ValidationError
from django.db import models, transaction

from ..context import current


def choices(*labels):
    """Choices stored as their display labels, so CSVs match the Sheet."""
    return [(label, label) for label in labels]


class FrozenError(ValidationError):
    """An edit touched fields that a freeze has locked."""

    def __init__(self, ref, fields, message=None):
        self.ref = ref
        self.fields = list(fields)
        if message is None:
            message = f"{ref} is frozen; these fields need a change request: {', '.join(self.fields)}"
        super().__init__(message)


class LiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(deleted=False)


class TrackedModel(models.Model):
    """Base for items that are logged, linked and (some of them) frozen."""

    KIND = ""
    CODE_FIELD = ""
    SIGNIFICANT_FIELDS: tuple = ()

    deleted = models.BooleanField(default=False)

    all_objects = models.Manager()
    objects = LiveManager()

    class Meta:
        abstract = True

    def __str__(self):
        return str(self.code)

    @property
    def code(self):
        return getattr(self, self.CODE_FIELD)

    @property
    def ref(self):
        return f"{self.KIND}:{self.code}"

    def subsystem_name(self):
        return None

    def owner_role_name(self):
        name = self.subsystem_name()
        if not name:
            return None
        from .domain import Subsystem

        sub = Subsystem.all_objects.filter(name=name).select_related("lead").first()
        return sub.lead.name if sub and sub.lead else None

    def is_frozen(self):
        return False

    def controlled_fields(self):
        return ()

    # --- The save pipeline -------------------------------------------------

    @classmethod
    def logged_fields(cls):
        return [f for f in cls._meta.concrete_fields if f.name != "id"]

    def _value_for_log(self, field):
        if field.is_relation:
            related = getattr(self, field.name)
            return None if related is None else str(related.code)
        value = getattr(self, field.attname)
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.isoformat()
        return value

    def diff_from(self, old):
        """{field name: [old, new]} for every changed field (all set fields when old is None)."""
        changes = {}
        for f in self.logged_fields():
            new = self._value_for_log(f)
            before = old._value_for_log(f) if old is not None else None
            if old is None:
                if new not in (None, "", False):
                    changes[f.name] = [None, new]
            elif before != new:
                changes[f.name] = [before, new]
        return changes

    def unfreezes(self, old):
        """True when this save would take a frozen item back to an editable state."""
        return False

    def guard(self, old, diff):
        """Refuse edits a freeze forbids unless an Approved change request lists the item."""
        from ..control import category_frozen, edit_allowed

        if old is None:
            if category_frozen(type(self), self) and not edit_allowed(self):
                raise FrozenError(self.ref, ["new item"], message=(
                    f"{self.ref} would be added after its baseline was frozen; "
                    "it needs an Approved change request that lists it."))
            return
        if category_frozen(type(self), self) and not category_frozen(type(self), old) and not edit_allowed(self):
            raise FrozenError(self.ref, [f for f in diff if f not in ("notes",)] or ["category"], message=(
                f"This change moves {self.ref} into a category frozen at its review; "
                "it needs an Approved change request that lists it."))
        if not old.is_frozen():
            return
        touched = [f for f in diff if f in old.controlled_fields()]
        if self.unfreezes(old):
            touched.append("status")
        if touched and not edit_allowed(self):
            raise FrozenError(self.ref, touched)

    def guard_delete(self):
        from ..control import category_frozen, edit_allowed

        if (self.is_frozen() or category_frozen(type(self), self)) and not edit_allowed(self):
            raise FrozenError(self.ref, ["deleted"], message=(
                f"{self.ref} is frozen; deleting it needs an Approved change request that lists it."))

    def check_dependents(self):
        """Refuse a delete that would leave other items dangling."""

    def after_change(self, old, diff, entry):
        """Flag every directly linked item when a significant field changed."""
        from ..ripple import on_change

        on_change(self, old, diff, entry)

    def save(self, *args, action=None, **kwargs):
        from .tracking import ChangeEntry

        with transaction.atomic():
            self.full_clean()
            old = type(self).all_objects.filter(pk=self.pk).first() if self.pk else None
            if old is not None and self.CODE_FIELD != "pk" and old.code != self.code:
                raise ValidationError({self.CODE_FIELD: "IDs can't be changed once created."})
            diff = self.diff_from(old)
            self.guard(old, diff)
            super().save(*args, **kwargs)
            entry = None
            if old is None or diff:
                ctx = current()
                entry = ChangeEntry.objects.create(
                    operator=ctx.operator, ref=self.ref,
                    action=action or ("create" if old is None else "update"),
                    changes=diff, reason=ctx.reason,
                    **({"change_request": ctx.change_request} if ctx.change_request is not None else {}),
                )
                self.after_change(old, diff, entry)
            return entry

    def soft_delete(self):
        self.guard_delete()
        self.check_dependents()
        self.deleted = True
        return self.save(action="delete")
