"""Project items: team, subsystems, mission, requirements, parts, interfaces, risks, schedule."""
from django.core.exceptions import ValidationError
from django.db import models

from .base import TrackedModel, choices

PROTECT = models.PROTECT

SUBSYSTEM_STATUS = choices("Not started", "Concept", "Design", "Build", "Test", "Done")
REQ_TYPES = choices("Objective", "Mission", "Functional", "Performance", "Allocated", "Derived")
VERIFICATION_METHODS = choices("Test", "Analysis", "Inspection", "Demonstration")
VERIFICATION_LEVELS = choices("System", "Subsystem", "Component")
REQ_STATUS = choices("Draft", "Frozen", "Verified")
PART_STATUS = choices("Candidate", "To source", "To buy", "Ordered", "Received", "To build", "Built")
IF_TYPES = choices("Power", "Data", "Mechanical", "Magnetic", "Thermal", "RF")
IF_STATUS = choices("Open", "Agreed", "Changed")
RISK_STATUS = choices("Open", "Mitigating", "Closed")
REVIEWS = choices("SRR", "PDR", "CDR", "TRR")
MILESTONE_STATUS = choices("Not started", "In progress", "Done")
TOOL_STATUS = choices("Not started", "In progress", "Ready", "Skipped")
TOOL_COST = choices("Free", "Ansys", "School license", "Check license")
ONE_TO_FIVE = [(i, str(i)) for i in range(1, 6)]


class Role(TrackedModel):
    KIND, CODE_FIELD = "role", "name"
    name = models.CharField("Role", max_length=100, unique=True)
    person = models.CharField("Name", max_length=100, blank=True)
    responsibilities = models.TextField("Responsibilities", blank=True)
    contact = models.CharField("Contact", max_length=200, blank=True)

    class Meta:
        ordering = ["id"]

    def check_dependents(self):
        from .control import ChangeRequest

        q = models.Q
        users = (
            [f"subsystem {s.name}" for s in Subsystem.objects.filter(lead=self)]
            + [r.code for r in Requirement.objects.filter(q(owner=self) | q(verification_lead=self))]
            + [r.code for r in Risk.objects.filter(owner=self)]
            + [i.code for i in Interface.objects.filter(q(owner_from=self) | q(owner_to=self))]
            + [cr.code for cr in ChangeRequest.objects.filter(state="Submitted") if self.name in cr.required_roles]
        )
        if users:
            raise ValidationError(f"Can't delete {self.name}: still used by {', '.join(users)}")


class Subsystem(TrackedModel):
    KIND, CODE_FIELD = "subsystem", "name"
    name = models.CharField("Subsystem", max_length=100, unique=True)
    lead = models.ForeignKey(Role, PROTECT, null=True, blank=True, verbose_name="Lead")
    status = models.CharField("Status", max_length=20, choices=SUBSYSTEM_STATUS, default="Not started")
    scope = models.TextField("Scope", blank=True)
    mass_allocation_g = models.FloatField("Mass allocation (g)", null=True, blank=True)
    is_flight = models.BooleanField("Flight hardware", default=True)
    req_prefixes = models.CharField("Requirement ID prefixes", max_length=100, blank=True)
    notes = models.TextField("Notes", blank=True)
    allocation_frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def is_frozen(self):
        return self.allocation_frozen

    def controlled_fields(self):
        return ("mass_allocation_g",)

    def unfreezes(self, old):
        return old.allocation_frozen and not self.allocation_frozen

    def check_dependents(self):
        from .budgets import PowerLoad

        users = (
            [p.code for p in self.part_set.filter(deleted=False)]
            + [i.code for i in Interface.objects.filter(models.Q(from_subsystem=self) | models.Q(to_subsystem=self))]
            + [r.code for r in self.risk_set.filter(deleted=False)]
            + [pl.component for pl in PowerLoad.objects.filter(subsystem=self)]
            + [r.code for r in Requirement.objects.all() if r.subsystem_name() == self.name]
        )
        if users:
            raise ValidationError(f"Can't delete {self.name}: used by {', '.join(users)}")

    def prefixes(self):
        return [p.strip() for p in self.req_prefixes.split(",") if p.strip()]

    def subsystem_name(self):
        return self.name


class MissionItem(TrackedModel):
    KIND, CODE_FIELD = "mission", "label"
    SIGNIFICANT_FIELDS = ("description",)
    order = models.IntegerField(default=0)
    label = models.CharField("Item", max_length=100, unique=True)
    description = models.TextField("Description", blank=True)
    frozen = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "id"]

    def subsystem_name(self):
        return "Systems"

    def owner_role_name(self):
        return "Systems lead"

    def is_frozen(self):
        return self.frozen

    def controlled_fields(self):
        return ("label", "description")

    def unfreezes(self, old):
        return old.frozen and not self.frozen


class Requirement(TrackedModel):
    KIND, CODE_FIELD = "requirement", "code"
    SIGNIFICANT_FIELDS = ("text", "type", "traced_from", "status", "verification_method")
    code = models.CharField("ID", max_length=30, unique=True)
    traced_from = models.CharField("Traced from", max_length=200, blank=True)
    type = models.CharField("Type", max_length=20, choices=REQ_TYPES)
    text = models.TextField("Requirement")
    rationale = models.TextField("Rationale", blank=True)
    owner = models.ForeignKey(Role, PROTECT, null=True, blank=True, related_name="owned_requirements", verbose_name="Owner")
    verification_method = models.CharField("Verification method", max_length=20, choices=VERIFICATION_METHODS, blank=True)
    verification_level = models.CharField("Verification level", max_length=20, choices=VERIFICATION_LEVELS, blank=True)
    verification_lead = models.ForeignKey(Role, PROTECT, null=True, blank=True, related_name="verifying_requirements", verbose_name="Verification lead")
    status = models.CharField("Status", max_length=20, choices=REQ_STATUS, default="Draft")
    verification_frozen = models.BooleanField(default=False)
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["id"]

    def clean(self):
        from ..rules import parent_codes, shall_count, valid_code

        errors = {}
        if self.code and not valid_code(self.code):
            errors["code"] = "IDs follow the scheme in docs/requirements/README.md (MO-, MIS-, SYS-F/SYS-P, or a subsystem prefix)."
        parents = parent_codes(self)
        missing = [c for c in parents if not Requirement.objects.filter(code=c).exists()]
        if missing:
            errors["traced_from"] = f"No such requirement: {', '.join(missing)}"
        elif self.type != "Objective" and not parents:
            errors["traced_from"] = "Every requirement except an Objective needs a parent."
        if self.type != "Objective" and self.text and shall_count(self.text) == 0:
            errors["text"] = "A requirement is one \"shall\" statement."
        if self.type == "Derived" and not self.rationale.strip():
            errors["rationale"] = "A Derived requirement's rationale names the design choice it comes from."
        if self.status != "Draft" and self.type != "Objective" and not self.verification_method:
            errors["verification_method"] = "Choose a verification method before leaving Draft."
        if self.status == "Verified" and (not self.pk or not self.evidence.filter(deleted=False).exists()):
            errors["status"] = "Attach evidence before marking a requirement Verified."
        if errors:
            raise ValidationError(errors)

    def is_frozen(self):
        return self.status in ("Frozen", "Verified")

    def controlled_fields(self):
        fields = ("code", "text", "type", "traced_from", "rationale", "owner")
        if self.verification_frozen:
            fields += ("verification_method", "verification_level", "verification_lead")
        return fields

    def unfreezes(self, old):
        return (old.is_frozen() and self.status == "Draft") or (old.verification_frozen and not self.verification_frozen)

    def check_dependents(self):
        from ..rules import parent_codes

        children = [r.code for r in Requirement.objects.exclude(pk=self.pk) if self.code in parent_codes(r)]
        if children:
            raise ValidationError(f"Can't delete {self.code}: traced from by {', '.join(children)}")

    def subsystem_name(self):
        best, best_len = None, -1
        for sub in Subsystem.all_objects.all():
            for prefix in sub.prefixes():
                if self.code.startswith(prefix) and len(prefix) > best_len:
                    best, best_len = sub.name, len(prefix)
        return best

    def owner_role_name(self):
        return self.owner.name if self.owner_id else None


class Evidence(TrackedModel):
    KIND, CODE_FIELD = "evidence", "pk"
    requirement = models.ForeignKey(Requirement, PROTECT, related_name="evidence")
    title = models.CharField("Title", max_length=200)
    url = models.URLField("Link", max_length=500, blank=True)
    added = models.DateField("Added", auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def subsystem_name(self):
        return self.requirement.subsystem_name()


class Part(TrackedModel):
    KIND, CODE_FIELD = "part", "code"
    SIGNIFICANT_FIELDS = ("item", "subsystem", "buy_qty", "unit_cost", "status", "flight_qty", "unit_mass_g")
    code = models.CharField("ID", max_length=30, unique=True)
    item = models.CharField("Item", max_length=200)
    subsystem = models.ForeignKey(Subsystem, PROTECT, verbose_name="Subsystem")
    buy_qty = models.IntegerField("Buy qty", null=True, blank=True)
    buy_qty_formula = models.CharField("Buy qty formula", max_length=50, blank=True)
    unit_cost = models.FloatField("Unit cost ($)", default=0)
    status = models.CharField("Status", max_length=20, choices=PART_STATUS, default="Candidate")
    link = models.URLField("Link", max_length=500, blank=True)
    flight_qty = models.IntegerField("Flight qty", default=0)
    unit_mass_g = models.FloatField("Unit mass (g)", default=0)
    supplier = models.CharField("Supplier", max_length=200, blank=True)
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["code"]

    def subsystem_name(self):
        return self.subsystem.name


class Interface(TrackedModel):
    KIND, CODE_FIELD = "interface", "code"
    SIGNIFICANT_FIELDS = ("from_subsystem", "to_subsystem", "type", "description", "connector", "status")
    code = models.CharField("ID", max_length=30, unique=True)
    from_subsystem = models.ForeignKey(Subsystem, PROTECT, related_name="interfaces_from", verbose_name="From")
    to_subsystem = models.ForeignKey(Subsystem, PROTECT, related_name="interfaces_to", verbose_name="To")
    type = models.CharField("Type", max_length=20, choices=IF_TYPES)
    description = models.TextField("Description", blank=True)
    connector = models.CharField("Connector / protocol", max_length=200, blank=True)
    owner_from = models.ForeignKey(Role, PROTECT, related_name="interfaces_owned_from", verbose_name="Owner (from)")
    owner_to = models.ForeignKey(Role, PROTECT, related_name="interfaces_owned_to", verbose_name="Owner (to)")
    status = models.CharField("Status", max_length=20, choices=IF_STATUS, default="Open")
    icd_link = models.URLField("ICD link", max_length=500, blank=True)
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["code"]

    def subsystem_name(self):
        return self.from_subsystem.name

    def is_frozen(self):
        return self.status in ("Agreed", "Changed")

    def controlled_fields(self):
        return ("code", "from_subsystem", "to_subsystem", "type", "description", "connector",
                "owner_from", "owner_to", "icd_link")

    def unfreezes(self, old):
        return old.is_frozen() and self.status == "Open"


class Risk(TrackedModel):
    KIND, CODE_FIELD = "risk", "code"
    SIGNIFICANT_FIELDS = ("likelihood", "consequence", "status", "mitigation")
    code = models.CharField("ID", max_length=30, unique=True)
    description = models.TextField("Risk")
    subsystem = models.ForeignKey(Subsystem, PROTECT, verbose_name="Subsystem")
    likelihood = models.IntegerField("Likelihood (1–5)", choices=ONE_TO_FIVE)
    consequence = models.IntegerField("Consequence (1–5)", choices=ONE_TO_FIVE)
    owner = models.ForeignKey(Role, PROTECT, null=True, blank=True, verbose_name="Owner")
    mitigation = models.TextField("Mitigation", blank=True)
    status = models.CharField("Status", max_length=20, choices=RISK_STATUS, default="Open")
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["code"]

    @property
    def score(self):
        return self.likelihood * self.consequence

    def subsystem_name(self):
        return self.subsystem.name

    def owner_role_name(self):
        return self.owner.name if self.owner_id else None


class Milestone(TrackedModel):
    KIND, CODE_FIELD = "milestone", "name"
    order = models.IntegerField(default=0)
    name = models.CharField("Milestone", max_length=200, unique=True)
    review = models.CharField("Review", max_length=10, choices=REVIEWS, blank=True)
    target_date = models.DateField("Target date", null=True, blank=True)
    entry_criteria = models.TextField("Entry criteria (what must be frozen or working)", blank=True)
    status = models.CharField("Status", max_length=20, choices=MILESTONE_STATUS, default="Not started")
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["order", "id"]

    def owner_role_name(self):
        return "Systems lead"


class SoftwareTool(TrackedModel):
    KIND, CODE_FIELD = "software", "tool"
    phase = models.CharField("Phase", max_length=100)
    tool = models.CharField("Tool", max_length=200, unique=True)
    owner = models.CharField("Owner", max_length=100, blank=True)
    status = models.CharField("Status", max_length=20, choices=TOOL_STATUS, default="Not started")
    cost = models.CharField("Cost", max_length=20, choices=TOOL_COST, default="Free")
    purpose = models.TextField("Purpose", blank=True)
    notes = models.TextField("Notes", blank=True)

    class Meta:
        ordering = ["id"]


class Resource(TrackedModel):
    KIND, CODE_FIELD = "resource", "title"
    title = models.CharField("Resource", max_length=200, unique=True)
    url = models.URLField("Link", max_length=500, blank=True)
    use_for = models.TextField("Use it for", blank=True)
    type = models.CharField("Type", max_length=50, blank=True)

    class Meta:
        ordering = ["id"]
