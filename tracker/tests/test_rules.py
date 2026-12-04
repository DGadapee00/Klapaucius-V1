import pytest
from django.core.exceptions import ValidationError

from core.models import Evidence, Requirement, Role, Subsystem
from core.rules import requirement_warnings, valid_code


def _req(code):
    return Requirement.objects.get(code=code)


def _new(**kw):
    base = dict(code="EPS-2", type="Allocated", traced_from="SYS-P2",
                text="The EPS shall supply 5 V to the radio.", owner=Role.objects.get(name="EPS lead"))
    base.update(kw)
    return Requirement(**base)


def test_bad_code(seeded):
    with pytest.raises(ValidationError):
        _new(code="XYZ-1").save()


def test_unknown_parent(seeded):
    with pytest.raises(ValidationError):
        _new(traced_from="NOPE-1").save()


def test_missing_parent(seeded):
    with pytest.raises(ValidationError):
        _new(type="Functional", traced_from="").save()


def test_missing_shall(seeded):
    with pytest.raises(ValidationError):
        _new(text="The EPS supplies 5 V.").save()


def test_derived_needs_rationale(seeded):
    with pytest.raises(ValidationError):
        _new(type="Derived", rationale="").save()


def test_leave_draft_needs_method(seeded):
    r = _req("SYS-F1")
    r.verification_method = ""
    r.status = "Frozen"
    with pytest.raises(ValidationError):
        r.save()


def test_verified_needs_evidence(seeded):
    r = _req("SYS-F1")
    r.status = "Verified"
    with pytest.raises(ValidationError):
        r.save()


def test_verified_with_evidence_saves(seeded):
    r = _req("SYS-F1")
    Evidence(requirement=r, title="Magnetometer test", url="https://example.org/report").save()
    r.status = "Verified"
    r.save()
    assert _req("SYS-F1").status == "Verified"


def test_valid_new_requirement(seeded):
    _new().save()
    assert _req("EPS-2").subsystem_name() == "EPS"


def test_objective_needs_no_parent(seeded):
    Requirement(code="MO-2", type="Objective", text="Learn integration.").save()


def test_valid_code(db):
    assert not valid_code("SYS-X1")


def test_warnings(seeded):
    assert requirement_warnings(_req("MIS-1")) == ["contains [TBD]"]
    r = _new(text="The EPS shall supply 5 V and shall supply 3.3 V.")
    assert requirement_warnings(r) == ["more than one 'shall'"]


def test_cannot_delete_parent(seeded):
    with pytest.raises(ValidationError) as exc:
        _req("SYS-F1").soft_delete()
    assert "SYS-P1" in str(exc.value) and "FSW-1" in str(exc.value)
    assert not _req("SYS-F1").deleted


def test_cannot_delete_used_subsystem(seeded):
    with pytest.raises(ValidationError):
        Subsystem.objects.get(name="EPS").soft_delete()


def test_can_delete_leaf_requirement(seeded):
    _req("FSW-1").soft_delete()
    assert not Requirement.objects.filter(code="FSW-1").exists()
