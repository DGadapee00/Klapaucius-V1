"""The shared base for every tracked item."""
from django.core.exceptions import ValidationError
from django.db import models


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
