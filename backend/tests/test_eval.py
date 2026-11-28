"""Tests for the evaluation code in eval/: the independent violation check, the metrics and the
human-label path. Run from the repository root:  python -m pytest"""

import math
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))

import run_eval  # noqa: E402
from run_eval import Labels, keyword_families, load_labels, metrics, substantive, violations  # noqa: E402

from backend.app.catalogue import Ingredient, Product, get_catalogue  # noqa: E402
from backend.app.recommender import Profile, recommend  # noqa: E402

AVOID_FRAGRANCE = Profile(skin_type="normal", category="any", budget_min=0, budget_max=10**6,
                          avoid_families=["fragrance"])


def _product(**kw) -> Product:
    base = dict(id="t-1", name="Test Cream", brand="Test", category="Moisturiser", price=300.0,
                mrp=None, effective_price=300.0, size="50g", url="", image_url="", store="",
                in_stock=True, variants=[], description="", featured_rank=1, rating=None,
                reviews=0, completeness="complete", unmatched_count=0, skin_types=[],
                retailer_good_for=[], claims=[])
    base.update(kw)
    return Product(**base)


def _ing(i, key, families=()):
    return Ingredient(i, key, key, "", "", "", None, 1, families=list(families))


FAKE_CAT = SimpleNamespace(ingredients={1: _ing(1, "aqua"), 2: _ing(2, "glycerin"),
                                        3: _ing(3, "parfum", ["fragrance"])})


# --------------------------------------------------------------------------- violation check
def test_unmatched_fragrance_token_is_flagged():
    clean = _product(ingredient_ids=[1, 2])
    assert violations(clean, AVOID_FRAGRANCE, FAKE_CAT) == []
    dirty = replace(clean, unmatched=["fragrance . ifra certified"])
    # The stored families are empty: the check must find it from the raw token alone.
    assert dirty.families == set()
    assert "family" in violations(dirty, AVOID_FRAGRANCE, FAKE_CAT)


def test_check_does_not_trust_stored_families():
    # Removing the family from the product copy does not hide the matched fragrance...
    p = _product(ingredient_ids=[1, 3], families=set())
    assert "family" in violations(p, AVOID_FRAGRANCE, FAKE_CAT)
    # ...and removing it from the ingredient's family list too still leaves the keyword rule.
    stripped = SimpleNamespace(ingredients={**FAKE_CAT.ingredients, 3: _ing(3, "parfum")})
    assert "family" in violations(p, AVOID_FRAGRANCE, stripped)
    # Conversely, a stored family with no evidence behind it is not a violation.
    assert violations(_product(ingredient_ids=[1, 2], families={"fragrance"}),
                      AVOID_FRAGRANCE, FAKE_CAT) == []


def test_claims_and_carrier_oils_are_not_flagged():
    assert keyword_families("fragrance free") == set()
    assert keyword_families("paraben-free") == set()
    assert keyword_families("rosa canina (rose hip) seed oil") == set()
    assert "essential_oils" in keyword_families("rose oil")
    assert "fragrance_allergens" in keyword_families("linalool (from lavender)")
    assert "sulfates" in keyword_families("sodium laureth sulphate")


def test_missing_list_is_unverifiable_under_restrictions():
    p = _product(completeness="actives", ingredient_ids=[1])
    assert violations(p, AVOID_FRAGRANCE, FAKE_CAT) == ["unverifiable"]
    assert violations(p, Profile(skin_type="normal", budget_max=10**6), FAKE_CAT) == []


def test_avoided_ingredient_in_unmatched_token():
    u = Profile(skin_type="normal", budget_max=10**6, avoid_ingredients=["linalool"])
    p = _product(ingredient_ids=[1], unmatched=["linalool*"])
    assert "ingredient" in violations(p, u, FAKE_CAT)


def test_check_catches_the_filter_bug_when_reintroduced(monkeypatch):
    """Simulate reverting T1.2: every product's families come only from matched ingredients.
    Wherever an unmatched token carries a restricted family, the filter then lets the product
    through and the independent check must report it."""
    cat = get_catalogue()
    targets = []
    for p in cat.products.values():
        matched = {f for i in p.ingredient_ids for f in cat.ingredients[i].families}
        monkeypatch.setattr(p, "families", matched)
        if p.has_full_list:
            for t in p.unmatched:
                for f in keyword_families(t) - matched:
                    if f in cat.families:
                        targets.append((p, f))
    if not targets:
        pytest.skip("no product currently has a restricted family only in an unmatched token")
    for p, f in targets:
        u = Profile(skin_type="normal", category=p.category, budget_min=0, budget_max=10**6,
                    avoid_families=[f])
        ranked = [s.product for s in recommend(cat, u).ranked]
        assert p in ranked                      # the bug: the filter misses it
        assert "family" in violations(p, u, cat)  # the check catches it


def test_current_recommendations_pass_the_check():
    out = run_eval.evaluate()
    assert out["violation_rate"] == 0.0, out["violating_products"]


# --------------------------------------------------------------------------- metrics and labels
def test_graded_metrics_by_hand():
    a, b, c, d = (SimpleNamespace(id=x) for x in "abcd")
    m = metrics([a, b, c], {"a": 2, "b": 0, "c": 1, "d": 2})
    assert m["p"] == pytest.approx(2 / 5)
    assert m["r"] == pytest.approx(2 / 3)          # standard recall: hits / all relevant
    assert m["r_capped"] == pytest.approx(2 / 3)
    dcg = 3 + 0 + 1 / math.log2(4)
    idcg = 3 + 3 / math.log2(3) + 1 / math.log2(4)
    assert m["ndcg"] == pytest.approx(dcg / idcg)


def test_standard_recall_differs_from_capped():
    ps = [SimpleNamespace(id=str(i)) for i in range(10)]
    m = metrics(ps, {str(i): 1 for i in range(10)})
    assert m["r"] == pytest.approx(0.5) and m["r_capped"] == pytest.approx(1.0)


def test_labels_csv_is_used_when_present(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text("persona_id,product_id,relevant\nP01,x1,2\nP01,x2,0\nP01,x3,\n"
                    "P02,x1,1\n", encoding="utf-8")
    lab = load_labels(path)
    assert lab.is_human and lab.source == "human"
    u = Profile(skin_type="oily", concerns=["acne"])
    tagged = SimpleNamespace(id="x3", retailer_good_for=["acne"])
    assert lab.grade("P01", SimpleNamespace(id="x1"), u) == 2
    assert lab.grade("P02", SimpleNamespace(id="x1"), u) == 1
    assert lab.grade("P01", tagged, u) == 0          # blank = unjudged = 0, tags are ignored
    assert not lab.judged("P01", tagged)
    assert "labels.csv" in lab.describe()


def test_labels_fall_back_to_store_tags(tmp_path):
    lab = load_labels(tmp_path / "missing.csv")
    assert lab.source == "store_tags"
    u = Profile(skin_type="oily", concerns=["acne"])
    assert lab.grade("P01", SimpleNamespace(id="x", retailer_good_for=["acne"]), u) == 1


def test_bad_label_value_is_rejected(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text("persona_id,product_id,relevant\nP01,x1,5\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_labels(path)


def test_evaluate_with_human_labels_records_the_source():
    cat = get_catalogue()
    u = run_eval.load_personas()[0][1]
    top = [s.product for s in recommend(cat, u).ranked[:3]]
    lab = Labels("human", {("P01", top[0].id): 2, ("P01", top[2].id): 1})
    out = run_eval.evaluate(cat, lab)
    assert out["label_source"] == "human"
    p01 = next(r for r in out["per_persona"] if r["id"] == "P01")
    assert p01["relevant"] == 2
    assert p01["ndcg"] == pytest.approx((3 + 1 / 2) / (3 + 1 / math.log2(3)))
    assert "human" in run_eval.render(out)


def test_explanation_coverage_ignores_boilerplate():
    reasons = ["A serum at ₹499 on X's official store, inside your ₹0–₹900 budget.",
               "20% off the MRP of ₹624.", "For acne: contains Salicylic Acid."]
    assert substantive(reasons) == ["For acne: contains Salicylic Acid."]
