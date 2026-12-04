"""Write the project out to plain files in the repo, and restore it from the JSON backup."""
import csv
import re
import time
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction

from . import models as m
from .calc import compute_figures, part_flight_mass, part_total_cost
from .registry import MODELS

TABLE_FILES = {
    "role": "roles", "subsystem": "subsystems", "mission": "mission", "requirement": "requirements",
    "part": "parts", "interface": "interfaces", "risk": "risks", "milestone": "milestones",
    "software": "software", "resource": "resources", "parameter": "parameters",
    "powerload": "power_loads", "modephase": "mode_phases", "datasource": "data_sources",
}
REQ_HEADER = ["ID", "Traced from", "Type", "Requirement", "Rationale", "Owner", "Verification method",
              "Verification level", "Verification lead", "Status", "Evidence"]
SW_HEADER = ["Phase", "Tool", "Owner", "Status", "Cost", "Purpose", "Notes"]
_GROUPS = ["MO-", "MIS-", "SYS-F", "SYS-P"]


def requirement_sort_key(code):
    group = next((i for i, g in enumerate(_GROUPS) if code.startswith(g)), len(_GROUPS))
    prefix, number = re.match(r"^(.*?)(\d*)$", code).groups()
    return (group, prefix, int(number) if number else 0)


def _write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path


def _cell(item, field):
    value = item._value_for_log(field)
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return value


def _requirements_rows():
    reqs = sorted(m.Requirement.objects.select_related("owner", "verification_lead"),
                  key=lambda r: requirement_sort_key(r.code))
    for r in reqs:
        evidence = "; ".join(e.url or e.title for e in r.evidence.filter(deleted=False))
        yield [r.code, r.traced_from, r.type, r.text, r.rationale, r.owner.name if r.owner else "",
               r.verification_method, r.verification_level,
               r.verification_lead.name if r.verification_lead else "", r.status, evidence]


def write_snapshot(repo_root: Path) -> list:
    repo_root = Path(repo_root)
    written = [
        _write_csv(repo_root / "docs" / "requirements" / "requirements.csv", REQ_HEADER, _requirements_rows()),
        _write_csv(repo_root / "software-stack.csv", SW_HEADER,
                   ([t.phase, t.tool, t.owner, t.status, t.cost, t.purpose, t.notes]
                    for t in m.SoftwareTool.objects.all())),
    ]
    data_dir = repo_root / "tracker" / "data"
    fig = compute_figures()
    for kind, filename in TABLE_FILES.items():
        model = MODELS[kind]
        fields = [f for f in model.logged_fields() if f.name != "deleted"]
        header = [str(f.verbose_name) for f in fields]
        extra = []
        if model is m.Part:
            extra = [("Total cost ($)", lambda p: part_total_cost(p, fig)), ("Flight mass (g)", part_flight_mass)]
        elif model is m.Risk:
            extra = [("Score", lambda r: r.score)]
        rows = []
        for item in model.objects.all():
            row = [_cell(item, f) for f in fields] + [fn(item) for _label, fn in extra]
            rows.append(["" if v is None else v for v in row])
        written.append(_write_csv(data_dir / f"{filename}.csv", header + [label for label, _fn in extra], rows))
    backup = data_dir / "backup.json"
    call_command("dumpdata", "core", indent=2, output=str(backup), verbosity=0)
    written.append(backup)
    return written


_FLUSH_ORDER = [m.SignOff, m.ReviewFlag, m.ChangeEntry, m.Link, m.Baseline, m.ChangeRequest]


@transaction.atomic
def restore(path: Path, force: bool = False) -> None:
    from .seed import _clear_all

    if m.Requirement.all_objects.exists() and not force:
        raise CommandError("Database is not empty; use --force to replace it with the backup.")
    for model in _FLUSH_ORDER:
        model.objects.all().delete()
    _clear_all()
    call_command("loaddata", str(path), verbosity=0)


def default_backup_path():
    return Path(settings.BASE_DIR) / "data" / "backup.json"


def last_snapshot_age_days(path=None):
    path = Path(path) if path else default_backup_path()
    if not path.exists():
        return None
    return (time.time() - path.stat().st_mtime) / 86400
