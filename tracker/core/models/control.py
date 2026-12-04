"""Change requests, sign-offs and review baselines."""
from django.db import models

from .domain import Interface, Role

CR_STATES = [(s, s) for s in ("Draft", "Submitted", "Approved", "Rejected", "Implemented")]
DECISIONS = [(d, d) for d in ("Approve", "Reject")]


class ChangeRequest(models.Model):
    code = models.CharField("ID", max_length=20, unique=True)
    title = models.CharField("Title", max_length=200)
    reason = models.TextField("Reason", blank=True)
    affected_refs = models.JSONField("Affected items", default=list, blank=True)
    state = models.CharField("State", max_length=20, choices=CR_STATES, default="Draft")
    required_roles = models.JSONField("Required sign-offs", default=list, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    implemented_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.code}: {self.title}"

    @property
    def ref(self):
        return f"cr:{self.code}"


class SignOff(models.Model):
    change_request = models.ForeignKey(ChangeRequest, models.CASCADE, null=True, blank=True, related_name="signoffs")
    interface = models.ForeignKey(Interface, models.PROTECT, null=True, blank=True, related_name="signoffs")
    role = models.ForeignKey(Role, models.PROTECT)
    person = models.CharField(max_length=100)
    decision = models.CharField(max_length=10, choices=DECISIONS)
    comment = models.TextField(blank=True)
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Baseline(models.Model):
    review = models.CharField(max_length=10, unique=True)
    created = models.DateTimeField(auto_now_add=True)
    operator = models.CharField(max_length=100)
    snapshot = models.JSONField(default=dict)
    waivers = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["created"]

    def __str__(self):
        return f"{self.review} baseline ({self.created:%Y-%m-%d})"
