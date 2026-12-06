"""Photo findings combined with the questionnaire answers."""

import re

from conftest import SRC
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.recommender import SCAN_CONCERNS, Profile, concern_weights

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
        assert post(c, scan={"oiliness": 0.5}).status_code == 422  # no photo model reports it
        assert post(c, scan={"sun": 0.5}).status_code == 422
        assert post(c, scan={"redness": 3}).status_code == 422


def test_every_photo_concern_is_accepted_and_matches_the_frontend():
    ts = (SRC / "ai" / "skinConcerns.ts").read_text(encoding="utf-8")
    listed = re.search(r"SCAN_CONCERNS: readonly ScanConcern\[\] = \[(.*?)\]", ts, re.S).group(1)
    assert set(re.findall(r'"(\w+)"', listed)) == set(SCAN_CONCERNS)
    with TestClient(app) as c:
        for concern in SCAN_CONCERNS:
            res = post(c, scan={concern: 0.8})
            assert res.status_code == 200, concern
            assert res.json()["results"], concern


def test_photo_and_answer_together_count_most():
    w = concern_weights(Profile(skin_type="oily", concerns=["acne"],
                                scan={"acne": 0.9, "dark_spots": 0.6}))
    assert w == {"acne": 1.9, "dark_spots": 0.6}
