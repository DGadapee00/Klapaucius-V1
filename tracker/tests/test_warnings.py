from core.calc import compute_figures
from core.models import Parameter
from core.warnings import dashboard_warnings


def _set(key, value):
    Parameter.objects.filter(key=key).update(value=value)


def _by_kind(kind):
    return [w for w in dashboard_warnings(compute_figures()) if w.kind == kind]


def test_seed_warnings(seeded):
    assert _by_kind("threshold") == []
    assert _by_kind("orphan") == []
    assert {w.ref for w in _by_kind("gap")} == {"requirement:ADCS-1"}
    assert {w.ref for w in _by_kind("requirement")} == {
        f"requirement:{c}" for c in ("MIS-1", "SYS-P1", "SYS-P2", "ADCS-1", "EPS-1", "FSW-1")}


def test_threshold_trips(seeded):
    _set("cost_budget", 500)
    found = _by_kind("threshold")
    assert len(found) == 1 and "cost" in found[0].message.lower()


def test_torquer_current(seeded):
    _set("torquer_drive_v", 30)
    assert any("torquer driver" in w.message.lower() for w in _by_kind("threshold"))


def test_uncomputable_figure_warns(seeded):
    _set("regulator_efficiency", 0)
    assert any("can't be computed" in w.message for w in _by_kind("threshold"))
