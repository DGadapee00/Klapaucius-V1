import csv
import io

import pytest
from django.core.management.base import CommandError

from core.models import Link, Part, Requirement
from core.snapshot import restore, write_snapshot

REQ_HEADER = ["ID", "Traced from", "Type", "Requirement", "Rationale", "Owner", "Verification method",
              "Verification level", "Verification lead", "Status", "Evidence"]
SW_HEADER = ["Phase", "Tool", "Owner", "Status", "Cost", "Purpose", "Notes"]


def _rows(path):
    return list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))


def test_requirements_csv_header_and_rows(seeded, tmp_path):
    write_snapshot(tmp_path)
    rows = _rows(tmp_path / "docs" / "requirements" / "requirements.csv")
    assert rows[0] == REQ_HEADER
    assert len(rows) == 10
    assert [r[0] for r in rows[1:4]] == ["MO-1", "MIS-1", "SYS-F1"]
    fsw = next(r for r in rows if r[0] == "FSW-1")
    assert fsw[1] == "SYS-F1; SYS-F2"
    assert fsw[5] == "OBC / FSW lead"


def test_software_csv_header(seeded, tmp_path):
    write_snapshot(tmp_path)
    rows = _rows(tmp_path / "software-stack.csv")
    assert rows[0] == SW_HEADER
    assert len(rows) == 32


def test_table_csvs_written(seeded, tmp_path):
    written = write_snapshot(tmp_path)
    names = {p.name for p in written}
    assert {"parts.csv", "interfaces.csv", "risks.csv", "parameters.csv", "backup.json"} <= names
    parts = _rows(tmp_path / "tracker" / "data" / "parts.csv")
    assert "Total cost ($)" in parts[0]


def test_unicode_bytes(seeded, tmp_path):
    r = Requirement.objects.get(code="SYS-P2")
    r.rationale = "Dipole in A·m² sets the detumble time."
    r.save()
    write_snapshot(tmp_path)
    raw = (tmp_path / "docs" / "requirements" / "requirements.csv").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert "A·m²".encode() in raw
    assert "±[TBD] nT".encode() in raw
    assert b"\r\n" not in raw


def test_round_trip(seeded, tmp_path):
    write_snapshot(tmp_path)
    counts = (Part.all_objects.count(), Link.objects.count())
    restore(tmp_path / "tracker" / "data" / "backup.json", force=True)
    assert (Part.all_objects.count(), Link.objects.count()) == counts
    assert Part.objects.get(code="P-07").unit_mass_g == 46


def test_restore_refuses_non_empty(seeded, tmp_path):
    write_snapshot(tmp_path)
    p = Part.objects.get(code="P-01")
    p.unit_cost = 99
    p.save()
    with pytest.raises(CommandError):
        restore(tmp_path / "tracker" / "data" / "backup.json")
    assert Part.objects.get(code="P-01").unit_cost == 99
