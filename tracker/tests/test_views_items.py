import pytest
from django.forms.models import model_to_dict

from core.models import ChangeEntry, Link, Part, Requirement
from core.registry import KINDS


def _form_data(obj, spec, **overrides):
    data = {}
    for name in spec.form_fields:
        value = model_to_dict(obj, fields=[name]).get(name)
        if value is None:
            value = ""
        if isinstance(value, bool):
            if value:
                data[name] = "on"
            continue
        data[name] = value
    data.update(overrides)
    return data


def test_every_list_page_renders(seeded, client):
    for slug in KINDS:
        assert client.get(f"/{slug}/").status_code == 200, slug


def test_unknown_kind_404(seeded, client):
    assert client.get("/nonsense/").status_code == 404


def test_part_list_has_sheet_columns(seeded, client):
    body = client.get("/parts/").content.decode()
    assert "Unit cost ($)" in body and "P-07" in body and "Total cost ($)" in body


def test_list_filter(seeded, client):
    body = client.get("/interfaces/?from_subsystem=OBC&to_subsystem=ADCS").content.decode()
    assert "IF-03" in body and "IF-05" in body and "IF-01" not in body


def test_quick_edit_saves_and_logs(seeded, client):
    client.post("/operator/", {"name": "Dalton", "next": "/parts/"})
    p = Part.objects.get(code="P-01")
    spec = KINDS["parts"]
    resp = client.post(f"/parts/{p.pk}/edit/?row=1", {"unit_cost": "41", "reason": "quote"})
    assert resp.status_code == 200, resp.content.decode()[:2000]
    assert Part.objects.get(code="P-01").unit_cost == 41
    p.refresh_from_db()
    assert p.item == "RM3100 magnetometer breakout"  # untouched fields kept
    e = ChangeEntry.objects.first()
    assert (e.reason, e.operator) == ("quote", "Dalton")
    assert "P-01" in resp.content.decode()
    assert spec.slug == "parts"


def test_row_form_fragment(seeded, client):
    p = Part.objects.get(code="P-01")
    body = client.get(f"/parts/{p.pk}/edit/?row=1").content.decode()
    assert 'name="unit_cost"' in body and 'name="reason"' in body


def test_full_edit_form(seeded, client):
    p = Part.objects.get(code="P-02")
    data = _form_data(p, KINDS["parts"], status="Ordered", reason="ordered today")
    resp = client.post(f"/parts/{p.pk}/edit/", data)
    assert resp.status_code == 302
    assert Part.objects.get(code="P-02").status == "Ordered"


def test_create(seeded, client):
    resp = client.post("/risks/new/", {
        "code": "R-08", "description": "If the gyro saturates, then rate data is lost.",
        "subsystem": Part.objects.get(code="P-02").subsystem_id, "likelihood": "2", "consequence": "3",
        "status": "Open", "reason": "new risk"})
    assert resp.status_code == 302
    assert ChangeEntry.objects.first().ref == "risk:R-08"


def test_detail_shows_links_and_history(seeded, client):
    p = Part.objects.get(code="P-07")
    body = client.get(f"/parts/{p.pk}/").content.decode()
    for text in ("IF-01", "EPS-1", "R-05", "Seed from Sheet revision 12"):
        assert text in body


def test_add_link_via_page(seeded, client):
    p = Part.objects.get(code="P-02")
    resp = client.post(f"/parts/{p.pk}/links/", {"kind": "affects", "other": "risk:R-03",
                                                  "direction": "upstream", "reason": "gyro drift"})
    assert resp.status_code == 302
    assert Link.objects.filter(kind="affects", source_ref="part:P-02", target_ref="risk:R-03").exists()


def test_remove_link_via_page(seeded, client):
    link = Link.objects.get(kind="affects", source_ref="part:P-07", target_ref="risk:R-05")
    resp = client.post(f"/links/{link.pk}/remove/", {"reason": "back in stock", "next": "/parts/"})
    assert resp.status_code == 302
    assert not Link.objects.filter(pk=link.pk).exists()


def test_frozen_quick_edit_is_400(seeded, client):
    Requirement.objects.filter(code="SYS-F1").update(status="Frozen")
    r = Requirement.objects.get(code="SYS-F1")
    resp = client.post(f"/requirements/{r.pk}/edit/?row=1",
                       {"text": "The spacecraft shall measure two axes.", "reason": "try"})
    assert resp.status_code == 400
    body = resp.content.decode()
    assert "change request" in body
    assert "/cr/new/?ref=requirement:SYS-F1" in body
    assert Requirement.objects.get(code="SYS-F1").text.startswith("The spacecraft shall measure the local")


def test_frozen_edit_needs_reason(seeded, client):
    Requirement.objects.filter(code="SYS-F1").update(status="Frozen")
    r = Requirement.objects.get(code="SYS-F1")
    resp = client.post(f"/requirements/{r.pk}/edit/?row=1", {"notes": "x", "reason": ""})
    assert resp.status_code == 400
    assert "reason" in resp.content.decode().lower()


def test_unicode_form_round_trip(seeded, client):
    r = Requirement.objects.get(code="SYS-P2")
    data = _form_data(r, KINDS["requirements"], reason="touch")
    resp = client.post(f"/requirements/{r.pk}/edit/", data)
    assert resp.status_code == 302, resp.content.decode()[:3000]
    assert "A·m²" in Requirement.objects.get(code="SYS-P2").text


def test_delete_with_dependents_shows_error(seeded, client):
    r = Requirement.objects.get(code="SYS-F1")
    resp = client.post(f"/requirements/{r.pk}/delete/", {"reason": "dup"})
    assert resp.status_code == 400
    assert "SYS-P1" in resp.content.decode()


def test_delete_leaf(seeded, client):
    p = Part.objects.get(code="P-13")
    resp = client.post(f"/parts/{p.pk}/delete/", {"reason": "not needed"})
    assert resp.status_code == 302
    assert not Part.objects.filter(code="P-13").exists()


def test_interface_form_has_no_status(seeded):
    assert "status" not in KINDS["interfaces"].form_fields


@pytest.mark.parametrize("slug", ["requirements", "parts", "interfaces", "risks"])
def test_detail_pages_render(seeded, client, slug):
    obj = KINDS[slug].model.objects.first()
    assert client.get(f"/{slug}/{obj.pk}/").status_code == 200


def test_list_links_render_as_anchors(seeded, client):
    body = client.get("/parts/").content.decode()
    assert '<a href="https://www.adafruit.com/products/4438" target="_blank" rel="noopener">link</a>' in body


def test_list_pages_link_their_views(seeded, client):
    for slug, view in (("requirements", "/requirements/tree/"), ("parts", "/parts/bom/"),
                       ("interfaces", "/interfaces/n2/"), ("risks", "/risks/grid/")):
        assert f'href="{view}"' in client.get(f"/{slug}/").content.decode(), slug
