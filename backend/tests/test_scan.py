"""Photo findings combined with the questionnaire answers."""

from fastapi.testclient import TestClient

from backend.app.main import app

BASE = {"skin_type": "oily", "concerns": ["acne"], "budget_max": 100000, "limit": 5}


def post(client, **extra):
    return client.post("/api/recommend", json={**BASE, **extra})


def test_scan_changes_the_ranking_and_explains_why():
    with TestClient(app) as c:
        plain = post(c).json()
        scanned = post(c, scan={"dark_circles": 1.0}).json()
    assert scanned["eligible"] == plain["eligible"]  # findings rank, they never filter
    assert [r["product"]["id"] for r in scanned["results"]] != \
        [r["product"]["id"] for r in plain["results"]]
    assert any("For dark circles and puffiness from your photo step" in t
               for r in scanned["results"] for t in r["reasons"])


def test_scan_never_brings_back_a_filtered_product():
    with TestClient(app) as c:
        res = post(c, scan={"redness": 1.0}, avoid_families=["fragrance"]).json()
    assert all("fragrance" not in r["product"]["families"] for r in res["results"])


def test_bad_findings_are_rejected():
    with TestClient(app) as c:
        assert post(c, scan={"wrinkles": 0.5}).status_code == 422
        assert post(c, scan={"redness": 3}).status_code == 422
