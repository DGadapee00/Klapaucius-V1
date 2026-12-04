import datetime

from django.forms.models import model_to_dict

from core.gates import gate_check
from core.models import Baseline, ChangeRequest, Interface, Part, Requirement
from core.registry import KINDS
from core.ripple import open_flags


def _form_data(obj, spec, **overrides):
    data = {}
    for name in spec.form_fields:
        value = model_to_dict(obj, fields=[name]).get(name)
        if isinstance(value, bool):
            if value:
                data[name] = "on"
            continue
        data[name] = "" if value is None else value
    data.update(overrides)
    return data


def _edit_part(client, code, **fields):
    p = Part.objects.get(code=code)
    resp = client.post(f"/parts/{p.pk}/edit/?row=1", {**fields, "reason": "test"})
    assert resp.status_code == 200, resp.content.decode()[:1500]


def test_clear_flag_page(seeded, client):
    _edit_part(client, "P-07", unit_mass_g="99")
    flag = open_flags("requirement:EPS-1").get()
    assert "EPS-1" in client.get("/review/").content.decode()
    resp = client.post(f"/review/{flag.pk}/clear/", {"note": "checked, still fine", "next": "/review/"})
    assert resp.status_code == 302
    flag.refresh_from_db()
    assert flag.clear_note == "checked, still fine" and not flag.is_open
    assert f"/review/{flag.pk}/clear/" not in client.get("/review/").content.decode()


def test_review_filter_by_owner_role(seeded, client):
    _edit_part(client, "P-07", unit_mass_g="99")
    assert "EPS-1" in client.get("/review/?role=EPS lead").content.decode()
    assert "EPS-1" not in client.get("/review/?role=Comms and ground station lead").content.decode()


def test_cr_end_to_end(seeded, client):
    iface = Interface.objects.get(code="IF-02")
    resp = client.post(f"/interfaces/{iface.pk}/agree/", {
        "person_from": "Avery", "person_to": "Blake"})
    assert resp.status_code == 302, resp.content.decode()[:1500]
    iface.refresh_from_db()
    assert iface.status == "Agreed"

    assert "interface:IF-02</textarea>" in client.get("/cr/new/?ref=interface:IF-02").content.decode()
    resp = client.post("/cr/new/", {"title": "Thicker wire", "reason": "Voltage drop",
                                    "refs": "interface:IF-02"})
    assert resp.status_code == 302, resp.content.decode()[:1500]
    cr = ChangeRequest.objects.get(code="CR-001")
    assert client.post("/cr/CR-001/submit/").status_code == 302
    cr.refresh_from_db()
    assert cr.state == "Submitted"
    for role in ("Systems lead", "EPS lead", "ADCS lead"):
        resp = client.post("/cr/CR-001/sign/", {"role": role, "person": "Sam", "decision": "Approve"})
        assert resp.status_code == 302, resp.content.decode()[:1500]
    cr.refresh_from_db()
    assert cr.state == "Approved"
    detail = client.get("/cr/CR-001/").content.decode()
    assert f"/interfaces/{iface.pk}/edit/?cr=CR-001" in detail

    iface.refresh_from_db()
    data = _form_data(iface, KINDS["interfaces"], description="Battery voltage, 22 AWG pair",
                      reason="CR-001")
    resp = client.post(f"/interfaces/{iface.pk}/edit/?cr=CR-001", data)
    assert resp.status_code in (200, 302), resp.content.decode()[:2000]
    iface.refresh_from_db()
    assert iface.description == "Battery voltage, 22 AWG pair"

    assert client.post("/cr/CR-001/implement/").status_code == 302
    iface.refresh_from_db()
    assert iface.status == "Agreed"
    detail = client.get("/cr/CR-001/").content.decode()
    assert "Battery voltage to the torquer drivers (VM)" in detail
    assert "Battery voltage, 22 AWG pair" in detail
    assert "Implemented" in detail


def test_cr_new_rejects_bad_ref(seeded, client):
    resp = client.post("/cr/new/", {"title": "x", "reason": "y", "refs": "part:NOPE-99\nnonsense"})
    assert resp.status_code == 400
    assert not ChangeRequest.objects.exists()


def test_cr_new_accepts_code_for_new_item(seeded, client):
    resp = client.post("/cr/new/", {"title": "New requirement", "reason": "y", "refs": "requirement:EPS-9"})
    assert resp.status_code == 302
    assert ChangeRequest.objects.get().affected_refs == ["requirement:EPS-9"]


def test_sign_wrong_role_400(seeded, client):
    client.post("/cr/new/", {"title": "t", "reason": "r", "refs": "interface:IF-02"})
    client.post("/cr/CR-001/submit/")
    resp = client.post("/cr/CR-001/sign/", {"role": "Structures lead", "person": "x", "decision": "Approve"})
    assert resp.status_code == 400


def test_gate_page_lists_warnings_and_freezes(seeded, client):
    body = client.get("/schedule/gate/SRR/").content.decode()
    assert "MIS-1" in body
    waivers = {f"waiver:{b.key}": "accepted at SRR" for b in gate_check("SRR")}
    resp = client.post("/schedule/gate/SRR/", waivers)
    assert resp.status_code == 302, resp.content.decode()[:1500]
    assert Requirement.objects.get(code="SYS-F1").status == "Frozen"
    assert Baseline.objects.filter(review="SRR").exists()


def test_gate_without_waivers_400(seeded, client):
    resp = client.post("/schedule/gate/SRR/", {})
    assert resp.status_code == 400
    assert not Baseline.objects.exists()
    assert Requirement.objects.get(code="SYS-F1").status != "Frozen"


def test_schedule_page(seeded, client):
    body = client.get("/schedule/").content.decode()
    assert "/schedule/gate/SRR/" in body and "/schedule/gate/TRR/" not in body
    assert "Detumble demo" in body


def test_log_filters(seeded, client):
    _edit_part(client, "P-01", unit_cost="41")
    _edit_part(client, "P-02", unit_cost="12")
    today = datetime.date.today().isoformat()
    body = client.get(f"/log/?kind=part&since={today}").content.decode()
    assert "part:P-01" in body and "part:P-02" in body
    body = client.get("/log/?cr=CR-999").content.decode()
    assert "part:P-01" not in body
    _edit_part(client, "P-07", unit_cost="30")
    body = client.get("/log/?subsystem=EPS").content.decode()
    assert "part:P-07" in body and "part:P-01" not in body
