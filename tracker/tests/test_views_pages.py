from core.models import Parameter, Part


def test_dashboard_figures(seeded, client):
    body = client.get("/").content.decode()
    for text in ("$663", "$1,000", "$337", "0 of 23", "354", "82%", "0.7", "733", "299",
                 "0 of 12", "0 of 31", "13.6", "1.23", "0.219", "SRR — System Requirements Review",
                 "Demonstrate magnetic detumbling"):
        assert text in body, text
    tiles = client.get("/").context["tiles"]
    values = {label: value for row in tiles for label, value in row}
    assert values["Runs per charge"] == "8"
    assert values["Requirements"] == "9"
    assert values["High risks (score ≥ 15)"] == "1"


def test_dashboard_panels(seeded, client):
    p = Part.objects.get(code="P-07")
    p.unit_mass_g = 48
    p.save()
    resp = client.get("/")
    body = resp.content.decode()
    review = body.split('id="needs-review"')[1].split("</section>")[0]
    assert "EPS-1" in review
    warnings = body.split('id="rule-warnings"')[1].split("</section>")[0]
    assert "ADCS-1" in warnings
    assert "Last snapshot" in body


def test_n2_counts(seeded, client):
    resp = client.get("/interfaces/n2/")
    matrix = resp.context["matrix"]
    assert matrix["OBC"]["ADCS"] == 3
    assert matrix["EPS"]["OBC"] == 1
    assert matrix["ADCS"]["ADCS"] == 1
    assert "/interfaces/?from_subsystem=OBC&amp;to_subsystem=ADCS" in resp.content.decode()


def test_risk_grid(seeded, client):
    grid = client.get("/risks/grid/").context["grid"]
    row = next(r for r in grid if r["likelihood"] == 4)
    cell = next(c for c in row["cells"] if c["consequence"] == 4)
    assert cell["risks"] == ["R-01"]
    assert cell["css"] == "risk-high"


def test_tree_shows_fsw1_under_both_parents(seeded, client):
    body = client.get("/requirements/tree/").content.decode()
    assert body.count(">FSW-1<") == 2


def test_bom(seeded, client):
    body = client.get("/parts/bom/").content.decode()
    assert "ADCS" in body and "Test equipment" in body and "375.70" in body


def test_budgets_and_calculators_render(seeded, client):
    assert client.get("/budgets/").status_code == 200
    resp = client.get("/calculators/")
    assert resp.status_code == 200
    body = resp.content.decode()
    assert "0.2185" in body and "42.4" in body


def test_budgets_show_sheet_totals(seeded, client):
    body = client.get("/budgets/").content.decode()
    for text in ("960", "354", "1040", "1225", "732.7", "298.8", "7.28", "662.66"):
        assert text in body, text


def test_zero_input_page_renders(seeded, client):
    Parameter.objects.filter(key="regulator_efficiency").update(value=0)
    for url in ("/", "/budgets/"):
        resp = client.get(url)
        assert resp.status_code == 200, url
        assert "—" in resp.content.decode()
    assert client.get("/calculators/").status_code == 200


def test_mission_page(seeded, client):
    body = client.get("/mission/").content.decode()
    assert "ConOps 4: Detumble" in body
