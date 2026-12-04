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

    class Meta:
        ordering = ["-timestamp", "-id"]
        verbose_name_plural = "change entries"

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} {self.operator} {self.action} {self.ref}"
