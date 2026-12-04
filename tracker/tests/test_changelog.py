import pytest
from django.core.exceptions import ValidationError

from core.context import change_context
from core.models import ChangeEntry, Part, Risk, Subsystem


def _p01():
    return Part.objects.get(code="P-01")


def test_update_logs_diff(seeded):
    with change_context(operator="Dalton", reason="price check"):
        p = _p01()
        p.unit_cost = 40.0
        p.save()
    e = ChangeEntry.objects.first()
    assert (e.ref, e.action, e.operator, e.reason) == ("part:P-01", "update", "Dalton", "price check")
    assert e.changes == {"unit_cost": [39.13, 40.0]}


def test_fk_logged_as_code(seeded):
    p = _p01()
    p.subsystem = Subsystem.objects.get(name="EPS")
    p.save()
    assert ChangeEntry.objects.first().changes == {"subsystem": ["ADCS", "EPS"]}


def test_no_entry_when_nothing_changed(seeded):
    before = ChangeEntry.objects.count()
    _p01().save()
    assert ChangeEntry.objects.count() == before


def test_code_cannot_change(seeded):
    p = _p01()
    p.code = "P-99"
    with pytest.raises(ValidationError):
        p.save()


def test_soft_delete_keeps_code(seeded):
    Part.objects.get(code="P-13").soft_delete()
    assert ChangeEntry.objects.first().action == "delete"
    eps = Subsystem.objects.get(name="EPS")
    with pytest.raises(ValidationError):
        Part(code="P-13", item="Reuse", subsystem=eps).save()


def test_full_clean_runs(seeded):
    r = Risk.objects.get(code="R-01")
    r.likelihood = 6
    with pytest.raises(ValidationError):
        r.save()


def test_seed_is_logged_as_import(seeded):
    e = ChangeEntry.objects.filter(ref="part:P-07", action="create").first()
    assert (e.action, e.operator, e.reason) == ("create", "import", "Seed from Sheet revision 12")
