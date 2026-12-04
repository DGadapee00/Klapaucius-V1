"""Load the project from a Sheet capture (see tests/fixtures/sheet_rev12.json)."""
import json
from pathlib import Path

from django.core.management.base import CommandError
from django.db import transaction

from . import models as m
from .context import change_context

# Deleted in reverse dependency order when --force is used.
_DOMAIN_MODELS = [
    m.Evidence, m.Parameter, m.PowerLoad, m.ModePhase, m.DataSource, m.Risk,
    m.Interface, m.Part, m.Requirement, m.MissionItem, m.Milestone,
    m.SoftwareTool, m.Resource, m.Subsystem, m.Role,
]


def _clear_all():
    m.Link.objects.all().delete()
    m.ReviewFlag.objects.all().delete()
    for model in _DOMAIN_MODELS:
        model.all_objects.all().delete()


def _role(roles, name):
    return roles[name] if name else None


@transaction.atomic
def load_seed(path: Path, force: bool = False) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if m.Requirement.all_objects.exists():
        if not force:
            raise CommandError("Database is not empty; use --force")
        _clear_all()
    with change_context(operator="import", reason="Seed from Sheet revision 12", suppress_ripple=True):
        _load(data)


def _load(data):
    roles = {}
    for r in data["roles"]:
        roles[r["name"]] = _create(m.Role, name=r["name"], person=r["person"],
                                   responsibilities=r["responsibilities"], contact=r["contact"])
    subs = {}
    for s in data["subsystems"]:
        subs[s["name"]] = _create(
            m.Subsystem, name=s["name"], lead=_role(roles, s["lead"]), status=s["status"],
            scope=s["scope"], mass_allocation_g=s["mass_allocation_g"], is_flight=s["is_flight"],
            req_prefixes=",".join(s["req_prefixes"]), notes=s["notes"],
        )
    for mi in data["mission_items"]:
        _create(m.MissionItem, order=mi["order"], label=mi["label"], description=mi["description"])
    for r in data["requirements"]:
        _create(
            m.Requirement, code=r["id"], traced_from="; ".join(r["traced_from"]), type=r["type"],
            text=r["text"], rationale=r["rationale"], owner=_role(roles, r["owner"]),
            verification_method=r["verification_method"], verification_level=r["verification_level"],
            verification_lead=_role(roles, r["verification_lead"]), status=r["status"],
        )
    parts = {}
    for p in data["parts"]:
        parts[p["id"]] = _create(
            m.Part, code=p["id"], item=p["item"], subsystem=subs[p["subsystem"]], buy_qty=p["buy_qty"],
            buy_qty_formula=p["buy_qty_formula"], unit_cost=p["unit_cost"], status=p["status"],
            link=p["link"], flight_qty=p["flight_qty"], unit_mass_g=p["unit_mass_g"],
            supplier=p["supplier"], notes=p["notes"],
        )
    for i in data["interfaces"]:
        _create(
            m.Interface, code=i["id"], from_subsystem=subs[i["from"]], to_subsystem=subs[i["to"]],
            type=i["type"], description=i["description"], connector=i["connector"],
            owner_from=roles[i["owner_from"]], owner_to=roles[i["owner_to"]], status=i["status"],
            icd_link=i["icd_link"], notes=i["notes"],
        )
    for k in data["risks"]:
        _create(
            m.Risk, code=k["id"], description=k["risk"], subsystem=subs[k["subsystem"]],
            likelihood=k["likelihood"], consequence=k["consequence"], owner=_role(roles, k["owner"]),
            mitigation=k["mitigation"], status=k["status"], notes=k["notes"],
        )
    for p in data["parameters"]:
        _create(
            m.Parameter, key=p["key"], label=p["label"], value=p["value"], unit=p["unit"],
            group=p["group"], note=p["note"], source_part=parts.get(p["source_part"]) if p["source_part"] else None,
        )
    for pl in data["power_loads"]:
        _create(
            m.PowerLoad, component=pl["component"], subsystem=subs[pl["subsystem"]], idle_mw=pl["idle_mw"],
            detumble_mw=pl["detumble_mw"], downlink_mw=pl["downlink_mw"], note=pl["note"], formula=pl["formula"],
        )
    for n, ph in enumerate(data["mode_phases"], start=1):
        _create(m.ModePhase, mode=ph["mode"], order=n, duration_min=ph["duration_min"], note=ph["note"])
    for d in data["data_sources"]:
        _create(m.DataSource, source=d["source"], channels=d["channels"], bits=d["bits"],
                rate_hz=d["rate_hz"], note=d["note"])
    for ms in data["milestones"]:
        _create(m.Milestone, order=ms["order"], name=ms["name"], review=ms["review"],
                target_date=ms["target_date"], entry_criteria=ms["entry_criteria"],
                status=ms["status"], notes=ms["notes"])
    for t in data["software_tools"]:
        _create(m.SoftwareTool, phase=t["phase"], tool=t["tool"], owner=t["owner"], status=t["status"],
                cost=t["cost"], purpose=t["purpose"], notes=t["notes"])
    for r in data["resources"]:
        _create(m.Resource, title=r["title"], url=r["url"], use_for=r["use_for"], type=r["type"])
    from .links import add_link

    for link in data.get("links", []):
        add_link(link["kind"], _code_to_ref(link["source"]), _code_to_ref(link["target"]))


def _code_to_ref(code):
    """The capture names link ends by bare ID (P-07, IF-01, R-05, EPS-1)."""
    if ":" in code:
        return code
    for prefix, kind in (("P-", "part"), ("IF-", "interface"), ("R-", "risk")):
        if code.startswith(prefix):
            return f"{kind}:{code}"
    return f"requirement:{code}"


def _create(model, **fields):
    obj = model(**fields)
    obj.save()
    return obj
