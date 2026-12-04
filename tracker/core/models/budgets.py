"""Budget and calculator inputs."""
from django.db import models

from .base import TrackedModel, choices
from .domain import Part, Subsystem

PARAM_GROUPS = choices("budget", "torquer", "detumble", "cage", "threshold")


class Parameter(TrackedModel):
    KIND, CODE_FIELD = "parameter", "key"
    key = models.CharField("Key", max_length=50, unique=True)
    label = models.CharField("Parameter", max_length=100)
    value = models.FloatField("Value")
    unit = models.CharField("Unit", max_length=20, blank=True)
    group = models.CharField("Group", max_length=20, choices=PARAM_GROUPS)
    note = models.TextField("Notes", blank=True)
    source_part = models.ForeignKey(Part, models.PROTECT, null=True, blank=True, verbose_name="Source part")
    frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def subsystem_name(self):
        return self.source_part.subsystem.name if self.source_part_id else None


class PowerLoad(TrackedModel):
    KIND, CODE_FIELD = "powerload", "component"
    component = models.CharField("Component", max_length=100, unique=True)
    subsystem = models.ForeignKey(Subsystem, models.PROTECT, verbose_name="Subsystem")
    idle_mw = models.FloatField("Idle (mW)", default=0)
    detumble_mw = models.FloatField("Detumble (mW)", null=True, blank=True)
    downlink_mw = models.FloatField("Downlink (mW)", default=0)
    note = models.TextField("Notes", blank=True)
    formula = models.CharField("Formula", max_length=50, blank=True)
    frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def subsystem_name(self):
        return self.subsystem.name


class ModePhase(TrackedModel):
    KIND, CODE_FIELD = "modephase", "mode"
    mode = models.CharField("Mode", max_length=50, unique=True)
    order = models.IntegerField(default=0)
    duration_min = models.FloatField("Duration (min)")
    note = models.TextField("Notes", blank=True)
    frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "id"]


class DataSource(TrackedModel):
    KIND, CODE_FIELD = "datasource", "source"
    source = models.CharField("Source", max_length=100, unique=True)
    channels = models.IntegerField("Channels")
    bits = models.IntegerField("Bits per sample")
    rate_hz = models.FloatField("Rate (Hz)")
    note = models.TextField("Notes", blank=True)
    frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]
