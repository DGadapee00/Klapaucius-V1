"""The change log, links between items, and needs-review flags."""
from django.db import models

ACTIONS = [(a, a) for a in ("create", "update", "delete", "link", "unlink", "state", "freeze")]


class ChangeEntry(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    operator = models.CharField(max_length=100)
    ref = models.CharField(max_length=200, db_index=True)
    action = models.CharField(max_length=10, choices=ACTIONS)
    changes = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True)
    change_request = models.ForeignKey("core.ChangeRequest", models.SET_NULL, null=True, blank=True,
                                       related_name="entries")

    class Meta:
        ordering = ["-timestamp", "-id"]
        verbose_name_plural = "change entries"

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} {self.operator} {self.action} {self.ref}"


LINK_KINDS = [(k, k) for k in ("satisfies", "constrains", "mitigates", "affects", "verifies", "implements")]


class Link(models.Model):
    kind = models.CharField(max_length=20, choices=LINK_KINDS)
    source_ref = models.CharField(max_length=200, db_index=True)
    target_ref = models.CharField(max_length=200, db_index=True)
    note = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["kind", "source_ref", "target_ref"], name="unique_link")]

    def __str__(self):
        return f"{self.source_ref} {self.kind} {self.target_ref}"


class ReviewFlag(models.Model):
    target_ref = models.CharField(max_length=200, db_index=True)
    source_ref = models.CharField(max_length=200)
    change_entry = models.ForeignKey(ChangeEntry, models.SET_NULL, null=True, blank=True)
    message = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
    cleared_at = models.DateTimeField(null=True, blank=True)
    cleared_by = models.CharField(max_length=100, blank=True)
    clear_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created", "-id"]

    @property
    def is_open(self):
        return self.cleared_at is None

    def __str__(self):
        return f"{self.target_ref} ← {self.message}"
