import pytest

from core.gates import GateBlocked, baseline_diff, freeze, gate_check
from core.models import Baseline, FrozenError, MissionItem, Milestone, Part, Requirement, Role


def _waive_all(review):
    return {b.key: "Accepted at review" for b in gate_check(review)}


def test_srr_gate_on_seed(seeded):
    found = gate_check("SRR")
    assert not [b for b in found if b.severity == "blocker"]
    assert {b.ref for b in found if b.severity == "warning"} == {
        "requirement:MIS-1", "requirement:SYS-P1", "requirement:SYS-P2"}


def test_freeze_requires_waivers(seeded):
    with pytest.raises(GateBlocked):
        freeze("SRR", {})
    assert not Baseline.objects.exists()


def test_freeze_requires_reasons(seeded):
    with pytest.raises(GateBlocked):
        freeze("SRR", {b.key: " " for b in gate_check("SRR")})


def test_freeze_srr(seeded):
    baseline = freeze("SRR", _waive_all("SRR"))
    status = dict(Requirement.objects.values_list("code", "status"))
    for code in ("MO-1", "MIS-1", "SYS-F1", "SYS-F2", "SYS-P1", "SYS-P2"):
        assert status[code] == "Frozen"
    for code in ("ADCS-1", "EPS-1", "FSW-1"):
        assert status[code] == "Draft"
    assert all(MissionItem.objects.values_list("frozen", flat=True))
    assert Milestone.objects.get(review="SRR").status == "Done"
    refs = set(baseline.snapshot)
    assert len([r for r in refs if r.startswith("requirement:")]) == 6
    assert len([r for r in refs if r.startswith("mission:")]) == 14


def test_new_system_requirement_after_srr_needs_cr(seeded):
    freeze("SRR", _waive_all("SRR"))
    adcs = Role.objects.get(name="ADCS lead")
    with pytest.raises(FrozenError):
        Requirement(code="SYS-F3", type="Functional", traced_from="MIS-1",
                    text="The spacecraft shall measure its body rate.", owner=adcs).save()
    Requirement(code="ADCS-2", type="Allocated", traced_from="MIS-1",
                text="The ADCS shall sample the gyro at 10 Hz.", owner=adcs).save()


def test_pdr_blocks_unagreed_interfaces(seeded):
    blockers = [b for b in gate_check("PDR") if "not Agreed" in b.message]
    assert len(blockers) == 12
    assert all(b.severity == "blocker" for b in blockers)


def test_open_flag_blocks(seeded):
    before = gate_check("SRR")
    p = Part.objects.get(code="P-07")
    p.unit_mass_g = 48
    p.save()
    assert gate_check("SRR") == before
    cdr = [b for b in gate_check("CDR") if b.severity == "blocker"]
    assert [b.ref for b in cdr] == ["requirement:EPS-1"]


def test_baseline_diff(seeded):
    baseline = freeze("SRR", _waive_all("SRR"))
    r = Requirement.objects.get(code="SYS-F1")
    r.notes = "x"
    r.save()
    assert baseline_diff(baseline, r) == {"notes": ("", "x")}


def test_freeze_twice_refused(seeded):
    freeze("SRR", _waive_all("SRR"))
    with pytest.raises(ValueError):
        freeze("SRR", {})


def test_trr_refused(seeded):
    with pytest.raises(ValueError):
        freeze("TRR", {})


def test_cdr_freezes_verification(seeded):
    freeze("CDR", _waive_all("CDR"))
    r = Requirement.objects.get(code="FSW-1")
    assert (r.status, r.verification_frozen) == ("Frozen", True)
    r.verification_method = "Analysis"
    with pytest.raises(FrozenError):
        r.save()
