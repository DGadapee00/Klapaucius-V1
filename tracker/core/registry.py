"""Kinds of tracked item, and refs like "part:P-07"."""
from . import models as m

MODELS = {
    cls.KIND: cls
    for cls in (
        m.Role, m.Subsystem, m.MissionItem, m.Requirement, m.Evidence, m.Part,
        m.Interface, m.Risk, m.Milestone, m.SoftwareTool, m.Resource,
        m.Parameter, m.PowerLoad, m.ModePhase, m.DataSource,
    )
}


def parse_ref(ref):
    kind, sep, code = ref.partition(":")
    if not sep or kind not in MODELS or not code:
        raise ValueError(f"Not a valid item reference: {ref!r}")
    return kind, code


def resolve(ref, include_deleted=False):
    try:
        kind, code = parse_ref(ref)
    except ValueError:
        return None
    model = MODELS[kind]
    manager = model.all_objects if include_deleted else model.objects
    field = "pk" if model.CODE_FIELD == "pk" else model.CODE_FIELD
    try:
        return manager.get(**{field: code})
    except (model.DoesNotExist, ValueError):
        return None


# --- Page specs ---------------------------------------------------------------
from dataclasses import dataclass, field  # noqa: E402


@dataclass(frozen=True)
class KindSpec:
    kind: str
    model: type
    label: str
    plural: str
    slug: str
    list_fields: list  # field names; "=key" means a computed column (see core.views.display.COMPUTED)
    form_fields: list
    computed: list = field(default_factory=list)

    def __post_init__(self):
        object.__setattr__(self, "computed", [c[1:] for c in self.list_fields if c.startswith("=")])


_SPECS = [
    KindSpec("requirement", m.Requirement, "Requirement", "Requirements", "requirements",
             ["code", "traced_from", "type", "text", "rationale", "owner", "verification_method",
              "verification_level", "verification_lead", "status", "=evidence"],
             ["code", "traced_from", "type", "text", "rationale", "owner", "verification_method",
              "verification_level", "verification_lead", "status", "notes"]),
    KindSpec("part", m.Part, "Part", "Parts", "parts",
             ["code", "item", "subsystem", "buy_qty", "unit_cost", "=total_cost", "status", "link",
              "flight_qty", "unit_mass_g", "=flight_mass", "supplier", "notes"],
             ["code", "item", "subsystem", "buy_qty", "buy_qty_formula", "unit_cost", "status", "link",
              "flight_qty", "unit_mass_g", "supplier", "notes"]),
    KindSpec("interface", m.Interface, "Interface", "Interfaces", "interfaces",
             ["code", "from_subsystem", "to_subsystem", "type", "description", "connector", "owner_from",
              "owner_to", "status", "icd_link", "notes"],
             ["code", "from_subsystem", "to_subsystem", "type", "description", "connector", "owner_from",
              "owner_to", "icd_link", "notes"]),
    KindSpec("risk", m.Risk, "Risk", "Risks", "risks",
             ["code", "description", "subsystem", "likelihood", "consequence", "=score", "owner",
              "mitigation", "status", "notes"],
             ["code", "description", "subsystem", "likelihood", "consequence", "owner", "mitigation",
              "status", "notes"]),
    KindSpec("subsystem", m.Subsystem, "Subsystem", "Subsystems", "subsystems",
             ["name", "lead", "status", "scope", "=subsystem_cost", "=subsystem_mass", "mass_allocation_g", "notes"],
             ["name", "lead", "status", "scope", "mass_allocation_g", "is_flight", "req_prefixes", "notes"]),
    KindSpec("mission", m.MissionItem, "Mission item", "Mission", "mission",
             ["label", "description"], ["order", "label", "description"]),
    KindSpec("milestone", m.Milestone, "Milestone", "Milestones", "milestones",
             ["name", "target_date", "entry_criteria", "status", "notes"],
             ["order", "name", "review", "target_date", "entry_criteria", "status", "notes"]),
    KindSpec("role", m.Role, "Role", "Team", "team",
             ["name", "person", "responsibilities", "contact"], ["name", "person", "responsibilities", "contact"]),
    KindSpec("software", m.SoftwareTool, "Software tool", "Software", "software",
             ["phase", "tool", "owner", "status", "cost", "purpose", "notes"],
             ["phase", "tool", "owner", "status", "cost", "purpose", "notes"]),
    KindSpec("resource", m.Resource, "Resource", "Resources", "resources",
             ["title", "url", "use_for", "type"], ["title", "url", "use_for", "type"]),
    KindSpec("parameter", m.Parameter, "Parameter", "Parameters", "parameters",
             ["label", "value", "unit", "group", "note", "source_part"],
             ["key", "label", "value", "unit", "group", "note", "source_part"]),
    KindSpec("powerload", m.PowerLoad, "Power load", "Power loads", "power-loads",
             ["component", "subsystem", "idle_mw", "=detumble_power", "downlink_mw", "note"],
             ["component", "subsystem", "idle_mw", "detumble_mw", "downlink_mw", "note", "formula"]),
    KindSpec("modephase", m.ModePhase, "Mode phase", "Mode phases", "mode-phases",
             ["mode", "duration_min", "note"], ["mode", "order", "duration_min", "note"]),
    KindSpec("datasource", m.DataSource, "Data source", "Data sources", "data-sources",
             ["source", "channels", "bits", "rate_hz", "=data_rate", "note"],
             ["source", "channels", "bits", "rate_hz", "note"]),
]

KINDS = {spec.slug: spec for spec in _SPECS}
SPEC_FOR_KIND = {spec.kind: spec for spec in _SPECS}


def url_for(item):
    if isinstance(item, m.Evidence):
        return url_for(item.requirement)
    spec = SPEC_FOR_KIND.get(item.KIND)
    return f"/{spec.slug}/{item.pk}/" if spec else None


def url_for_ref(ref):
    item = resolve(ref, include_deleted=True)
    return url_for(item) if item is not None else None
