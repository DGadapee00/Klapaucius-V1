"""Regression tests for the final whole-branch review's Important findings."""
import pytest
from django.core.exceptions import ValidationError

from core.context import change_context
from core.control import create_cr, implement, sign, submit
from core.gates import freeze, gate_check
from core.models import Baseline, ChangeRequest, FrozenError, Requirement, Role, Subsystem


def _waive_all(review):
    return {b.key: "Accepted at review" for b in gate_check(review)}


def _approve(refs):
    cr = create_cr("Change", "Because", refs)
    submit(cr)
    for role in cr.required_roles:
        sign(cr, role, "Someone", "Approve")
    cr.refresh_from_db()
    assert cr.state == "Approved"
    return cr


# 1. A gate item the freeze itself can't satisfy is not waivable, and never a 500.
def test_missing_verification_method_is_not_waivable(seeded, client):
    r = Requirement.objects.get(code="SYS-F1")
    r.verification_method = ""
    r.save()
    blockers = [b for b in gate_check("SRR") if b.ref == "requirement:SYS-F1"]
    assert blockers and not all(b.waivable for b in blockers)
    resp = client.post("/schedule/gate/SRR/", {f"waiver:{b.key}": "ok" for b in gate_check("SRR")})
    assert resp.status_code == 400
    assert "must be fixed" in resp.content.decode().lower()
    assert not Baseline.objects.exists()


# 2. Implement locks the listed items again.
def test_implement_relocks_requirement_added_under_cr(seeded):
    freeze("SRR", _waive_all("SRR"))
    cr = _approve(["requirement:SYS-F9"])
    with change_context(change_request=cr, reason="CR"):
        Requirement(code="SYS-F9", traced_from="MIS-1", type="Functional", verification_method="Test",
                    text="The spacecraft shall report its body rate.").save()
    implement(cr)
    r = Requirement.objects.get(code="SYS-F9")
    assert r.status == "Frozen"
    r.text = "The spacecraft shall report its body rate twice."
    with pytest.raises(FrozenError):
        r.save()


def test_implement_relocks_requirement_unfrozen_under_cr(seeded):
    freeze("SRR", _waive_all("SRR"))
    cr = _approve(["requirement:SYS-F1"])
    with change_context(change_request=cr, reason="CR"):
        r = Requirement.objects.get(code="SYS-F1")
        r.status = "Draft"
        r.save()
    implement(cr)
    assert Requirement.objects.get(code="SYS-F1").status == "Frozen"


# 3. A subsystem whose ID prefix live requirements use can't be deleted.
def test_subsystem_delete_refused_while_its_prefix_is_used(seeded):
    Subsystem(name="Payload", req_prefixes="PAY-").save()
    pay = Subsystem.objects.get(name="Payload")
    Requirement(code="PAY-1", traced_from="SYS-F1", type="Allocated",
                text="The payload shall do one thing.").save()
    with pytest.raises(ValidationError) as exc:
        pay.soft_delete()
    assert "PAY-1" in str(exc.value)
    assert Subsystem.objects.filter(name="Payload").exists()


# 4. A role that is still in use can't be deleted.
def test_role_delete_refused_while_in_use(seeded):
    with pytest.raises(ValidationError) as exc:
        Role.objects.get(name="ADCS lead").soft_delete()
    assert "ADCS" in str(exc.value)
    assert Role.objects.filter(name="ADCS lead").exists()


def test_role_required_by_open_cr_cannot_be_deleted(seeded):
    Role(name="Payload lead").save()
    cr = create_cr("x", "y", ["requirement:EPS-1"])
    cr.required_roles = ["Payload lead"]
    cr.state = "Submitted"
    cr.save()
    with pytest.raises(ValidationError):
        Role.objects.get(name="Payload lead").soft_delete()


# 7. Moving an item into a frozen category needs a change request.
def test_type_change_into_frozen_category_needs_cr(seeded):
    freeze("SRR", _waive_all("SRR"))
    r = Requirement.objects.get(code="ADCS-1")
    r.type = "Performance"
    with pytest.raises(FrozenError):
        r.save()


def test_new_flight_subsystem_after_pdr_needs_cr(seeded):
    freeze("SRR", _waive_all("SRR"))
    freeze("PDR", _waive_all("PDR"))
    with pytest.raises(FrozenError):
        Subsystem(name="Payload", req_prefixes="PAY-", is_flight=True).save()
    Subsystem(name="Bench", req_prefixes="BEN-", is_flight=False).save()
    s = Subsystem.objects.get(name="Bench")
    s.is_flight = True
    with pytest.raises(FrozenError):
        s.save()
