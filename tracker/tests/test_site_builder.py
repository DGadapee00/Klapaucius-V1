import re

from django.test import override_settings

from core.models import ChangeEntry

BASE = "/Klapaucius-V1/"
LINK = re.compile(r'(?:href|src)="([^"]*)"')


def _build(tmp_path):
    from core.site_builder import build_site

    out = tmp_path / "site"
    build_site(out, BASE)
    return out


def _html_files(out):
    return [p for p in out.rglob("*.html")]


def test_page_path():
    from core.site_builder import page_path

    assert page_path("/") == ""
    assert page_path("/parts/") == "parts"
    assert page_path("/interfaces/?from_subsystem=Test equipment&to_subsystem=ADCS").startswith(
        "interfaces/q/from_subsystem-test-equipment--to_subsystem-adcs-")
    assert page_path("/log/?page=2").startswith("log/q/page-2-")
    assert page_path("/log/?page=1") == "log"


def test_page_path_distinct_queries_never_collide():
    from core.site_builder import page_path

    urls = ["/interfaces/?from_subsystem=EPS", "/interfaces/?from_subsystem=Eps",
            "/interfaces/?from_subsystem=OBC / FSW", "/interfaces/?from_subsystem=OBC-FSW",
            "/interfaces/?from_subsystem=Тест", "/interfaces/?from_subsystem=Структура"]
    assert len({page_path(u) for u in urls}) == len(urls)


def test_skipped_link_fails_the_build():
    import pytest
    from core.site_builder import SiteBuildError, rewrite_page

    with pytest.raises(SiteBuildError):
        rewrite_page("/parts/1/", '<a class="button" href="/parts/1/edit/">Edit</a>', BASE)


def test_refuses_to_replace_a_folder_that_isnt_a_site(seeded, tmp_path):
    import pytest
    from core.site_builder import SiteBuildError, build_site

    (tmp_path / "db.sqlite3").write_text("precious")
    with pytest.raises(SiteBuildError):
        build_site(tmp_path, BASE)
    assert (tmp_path / "db.sqlite3").read_text() == "precious"
    out = tmp_path / "site"
    build_site(out, BASE)
    build_site(out, BASE)  # a previous build can be replaced


def test_site_has_core_pages(seeded, tmp_path):
    out = _build(tmp_path)
    index = (out / "index.html").read_text()
    assert "$663" in index and "Read-only copy" in index
    for page in ("parts", "interfaces/n2", "calculators", "log", "budgets", "schedule", "review", "cr"):
        assert (out / page / "index.html").exists(), page
    assert (out / "static" / "core" / "app.css").exists()


def test_site_has_no_edit_controls(seeded, tmp_path):
    out = _build(tmp_path)
    for f in _html_files(out):
        text = f.read_text()
        for bad in ('method="post"', "/edit/", "/new/", "data-edit-url", 'name="csrfmiddlewaretoken"'):
            assert bad not in text, (f, bad)


def test_every_internal_link_resolves(seeded, tmp_path):
    out = _build(tmp_path)
    for f in _html_files(out):
        for url in LINK.findall(f.read_text()):
            if url.startswith(("http://", "https://", "#", "mailto:")):
                continue
            assert url.startswith(BASE), (f, url)
            rel = url[len(BASE):].split("#")[0]
            target = out / rel
            assert (target / "index.html").exists() or target.is_file(), (f, url)


def test_n2_filtered_page_written(seeded, tmp_path):
    out = _build(tmp_path)
    n2 = (out / "interfaces" / "n2" / "index.html").read_text()
    from core.site_builder import page_path

    rel = page_path("/interfaces/?from_subsystem=OBC&to_subsystem=ADCS")
    assert BASE + rel + "/" in n2
    page = (out / rel / "index.html").read_text()
    assert "IF-03" in page and "IF-01" not in page


def test_log_pagination(seeded, tmp_path):
    assert ChangeEntry.objects.count() > 100
    out = _build(tmp_path)
    from core.site_builder import page_path

    assert (out / page_path("/log/?page=2") / "index.html").exists()


def test_read_only_refuses_post(seeded, client):
    with override_settings(TRACKER_READ_ONLY=True):
        assert client.post("/operator/", {"name": "x"}).status_code == 403
        assert client.get("/parts/").status_code == 200


def test_live_app_still_editable(seeded, client):
    body = client.get("/parts/").content.decode()
    assert "data-edit-url" in body and "Read-only copy" not in body
