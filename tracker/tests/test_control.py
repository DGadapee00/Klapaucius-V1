import pytest
from django.core.exceptions import ValidationError

from core.context import change_context
from core.control import agree_interface, create_cr, implement, required_roles, sign, submit
from core.models import ChangeEntry, FrozenError, Interface, Requirement


def _req(code):
    return Requirement.objects.get(code=code)


def freeze_req(code):
    r = _req(code)
    r.status = "Frozen"
    r.save()
    return r


def _approved_cr(refs, roles):
    cr = create_cr("Fix wording", "Clarify", refs)
    submit(cr)
    for role in roles:
        sign(cr, role, "Someone", "Approve")
    cr.refresh_from_db()
    return cr


def test_frozen_requirement_blocks_text_edit(seeded):
    freeze_req("SYS-F1")
    r = _req("SYS-F1")
    r.text = "The spacecraft shall measure the field on two axes."
    with pytest.raises(FrozenError) as exc:
        r.save()
    assert "text" in exc.value.fields


def test_frozen_allows_working_fields(seeded):
    freeze_req("SYS-F1")
    r = _req("SYS-F1")
    r.notes = "Discussed at SRR prep"
    r.save()


def test_unfreeze_needs_cr(seeded):
    freeze_req("SYS-F1")
    r = _req("SYS-F1")
    r.status = "Draft"
    with pytest.raises(FrozenError):
        r.save()


def test_cr_allows_edit(seeded):
    freeze_req("SYS-F1")
    cr = _approved_cr(["requirement:SYS-F1"], ["ADCS lead"])
    assert cr.state == "Approved"
    with change_context(change_request=cr):
        r = _req("SYS-F1")
        r.text = "The spacecraft shall measure the local magnetic field vector on three orthogonal axes."
        r.save()
    assert ChangeEntry.objects.first().change_request == cr


def test_cr_does_not_cover_other_items(seeded):
    freeze_req("SYS-F1")
    freeze_req("SYS-F2")
    cr = _approved_cr(["requirement:SYS-F1"], ["ADCS lead"])
    with change_context(change_request=cr):
        r = _req("SYS-F2")
        r.text = "The spacecraft shall generate a dipole."
        with pytest.raises(FrozenError):
            r.save()


def test_required_roles_interface(seeded):
    assert required_roles(create_cr("t", "r", ["interface:IF-02"])) == {"Systems lead", "EPS lead", "ADCS lead"}


def test_required_roles_requirement(seeded):
    assert required_roles(create_cr("t", "r", ["requirement:SYS-F1"])) == {"ADCS lead"}
    assert required_roles(create_cr("t", "r", ["requirement:EPS-1"])) == {"EPS lead"}


def test_required_roles_parameter(seeded):
    assert required_roles(create_cr("t", "r", ["parameter:battery_capacity_mah"])) == {"Systems lead", "EPS lead"}


def test_required_roles_new_requirement(seeded):
    assert required_roles(create_cr("t", "r", ["requirement:EPS-9"])) == {"EPS lead"}


def test_reject(seeded):
    freeze_req("SYS-F1")
    cr = create_cr("t", "r", ["requirement:SYS-F1"])
    submit(cr)
    sign(cr, "ADCS lead", "A", "Reject")
    cr.refresh_from_db()
    assert cr.state == "Rejected"
    with change_context(change_request=cr):
        r = _req("SYS-F1")
        r.text = "The spacecraft shall do something else."
        with pytest.raises(FrozenError):
            r.save()


def test_sign_requires_listed_role(seeded):
    cr = create_cr("t", "r", ["requirement:SYS-F1"])
    submit(cr)
    with pytest.raises(ValidationError):
        sign(cr, "Structures lead", "S", "Approve")


def test_sign_requires_submitted(seeded):
    cr = create_cr("t", "r", ["requirement:SYS-F1"])
    with pytest.raises(ValidationError):
        sign(cr, "ADCS lead", "A", "Approve")


def test_cr_codes_increment(seeded):
    assert create_cr("a", "r", []).code == "CR-001"
    assert create_cr("b", "r", []).code == "CR-002"


def test_interface_lifecycle(seeded):
    iface = Interface.objects.get(code="IF-02")
    with pytest.raises(ValidationError):
        agree_interface(iface, [("EPS lead", "A")])
    agree_interface(iface, [("EPS lead", "A"), ("ADCS lead", "B")])
    iface.refresh_from_db()
    assert iface.status == "Agreed"
    iface.description = "Battery voltage (3.0–4.2 V) to the torquer drivers"
    with pytest.raises(FrozenError):
        iface.save()
    cr = _approved_cr(["interface:IF-02"], ["Systems lead", "EPS lead", "ADCS lead"])
    assert Interface.objects.get(code="IF-02").status == "Changed"
    with change_context(change_request=cr):
        iface = Interface.objects.get(code="IF-02")
        iface.description = "Battery voltage (3.0–4.2 V) to the torquer drivers"
        iface.save()
    implement(cr)
    assert Interface.objects.get(code="IF-02").status == "Agreed"
    cr.refresh_from_db()
    assert cr.state == "Implemented"


def test_agree_same_owner_role(seeded):
    iface = Interface.objects.get(code="IF-08")  # ADCS lead on both sides
    agree_interface(iface, [("ADCS lead", "A")])
    assert Interface.objects.get(code="IF-08").status == "Agreed"


def test_soft_delete_frozen_needs_cr(seeded):
    iface = Interface.objects.get(code="IF-08")
    agree_interface(iface, [("ADCS lead", "A")])
    with pytest.raises(FrozenError):
        Interface.objects.get(code="IF-08").soft_delete()
