"""QA invariant tests for the recommender, run over generated profiles on the real catalogue."""

import itertools
import random
import sys
from pathlib import Path

import pytest

from backend.app.catalogue import get_catalogue
from backend.app.recommender import (
    DEFAULT_WEIGHTS,
    EXCLUSION_REASONS,
    SKIN_TYPES,
    Profile,
    combine,
    component_scores,
    recommend,
    validate,
)

PIPELINE = Path(__file__).resolve().parents[2] / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))
from reference import family_of_unmatched  # noqa: E402

CAT = get_catalogue()
FAMILIES = list(CAT.families)
CONCERNS = list(CAT.concerns)
CATEGORIES = ["any", *CAT.categories]
KEYS = sorted(CAT.by_key)
LIMIT = 20


def random_profile(rng: random.Random) -> Profile:
    lo = rng.choice([0, 0, 100, 300, 800])
    hi = rng.choice([lo, lo + 1, lo + 200, lo + 600, 1600, 5000])
    kind = rng.random()
    return Profile(
        skin_type=rng.choice(SKIN_TYPES),
        sensitivity=rng.choice(["low", "high"]),
        concerns=rng.sample(CONCERNS, rng.randint(0, 4)),
        category=rng.choice(CATEGORIES),
        budget_min=lo, budget_max=hi,
        avoid_families=rng.sample(FAMILIES, rng.randint(0, 4)) if kind < 0.6 else [],
        avoid_ingredients=rng.sample(KEYS, rng.randint(0, 3)) if kind > 0.3 else [],
        prefer_ingredients=[],
    )


def with_prefs(rng: random.Random, u: Profile) -> Profile:
    pool = [k for k in KEYS if k not in u.avoid_ingredients]
    u.prefer_ingredients = rng.sample(pool, rng.randint(0, 3))
    return u


def profiles(n: int = 400):
    rng = random.Random(20261129)
    return [with_prefs(rng, random_profile(rng)) for _ in range(n)]


def tokens_families(p) -> set[str]:
    out: set[str] = set()
    for t in p.unmatched:
        out.update(family_of_unmatched(t))
    return out


def check_invariants(u: Profile, res, limit: int = LIMIT):
    assert not validate(u, CAT), validate(u, CAT)
    top = res.ranked[:limit]
    restricted = bool(u.avoid_families or u.avoid_ingredients)
    avoid_ids = {CAT.by_key[k].id for k in u.avoid_ingredients}
    assert len(top) <= limit
    assert len({s.product.id for s in res.ranked}) == len(res.ranked)
    scores = [s.score for s in res.ranked]
    assert scores == sorted(scores, reverse=True)
    for s in res.ranked:
        p = s.product
        assert -1e-9 <= s.score <= 1 + 1e-9, (p.id, s.score, s.parts)
        if u.category != "any":
            assert p.category == u.category
        assert u.budget_min <= p.effective_price <= u.budget_max
        if restricted:
            assert p.completeness in ("complete", "partial"), p.id
            assert not (p.families & set(u.avoid_families)), p.id
            assert not (tokens_families(p) & set(u.avoid_families)), (p.id, p.unmatched)
            assert not (avoid_ids & set(p.ingredient_ids)), p.id
    assert res.eligible_count == len(res.ranked)
    assert set(res.excluded) == set(EXCLUSION_REASONS)
    assert res.eligible_count + sum(res.excluded.values()) == len(CAT.products)


@pytest.fixture(scope="module")
def generated():
    return profiles()


def test_generated_profiles_hold_invariants(generated):
    for u in generated:
        res = recommend(CAT, u, explain_top=LIMIT)
        check_invariants(u, res)
        picked = {CAT.concerns[c].lower() for c in u.concerns}
        others = {CAT.concerns[c].lower() for c in CONCERNS if c not in u.concerns} - picked
        for s in res.ranked[:LIMIT]:
            assert s.reasons, s.product.id
            for r in s.reasons:
                if r.startswith("For "):
                    assert any(r.startswith(f"For {lab}:") for lab in picked), r
            for w in s.warnings:
                if w.startswith("Nothing in the ingredient list is matched to "):
                    assert not any(w.endswith(f"to {o}.") for o in others), w


def test_avoid_ingredient_never_returned_even_when_present_in_many():
    common = sorted(CAT.ingredients.values(), key=lambda i: -i.product_count)[:30]
    for ing in common:
        u = Profile("oily", avoid_ingredients=[ing.key], budget_max=5000)
        res = recommend(CAT, u)
        assert res.ranked, ing.key
        for s in res.ranked:
            assert ing.id not in s.product.ingredient_ids


def test_each_family_alone_excludes_flagged_products():
    for f in FAMILIES:
        u = Profile("normal", avoid_families=[f], budget_max=5000)
        res = recommend(CAT, u)
        check_invariants(u, res)
        assert all(f not in s.product.families for s in res.ranked)


def test_all_families_avoided():
    u = Profile("normal", avoid_families=FAMILIES, budget_max=5000)
    res = recommend(CAT, u, explain_top=50)
    check_invariants(u, res)
    for s in res.ranked:
        assert not s.product.families


def test_every_concern_selected_is_rejected_over_four_but_four_works():
    u = Profile("oily", concerns=CONCERNS)
    assert any("four" in e for e in validate(u, CAT))
    u = Profile("oily", concerns=CONCERNS[:4], budget_max=5000)
    check_invariants(u, recommend(CAT, u, explain_top=LIMIT))


def test_every_concern_scoring_directly_stays_in_range():
    u = Profile("oily", concerns=CONCERNS, budget_max=5000)
    for p in CAT.products.values():
        assert 0 <= combine(component_scores(p, u, CAT)) <= 1 + 1e-9


def test_impossible_budget():
    for lo, hi in [(5000, 6000), (0, 0), (0.5, 0.9)]:
        u = Profile("dry", budget_min=lo, budget_max=hi)
        res = recommend(CAT, u)
        assert res.ranked == []
        assert res.eligible_count + sum(res.excluded.values()) == len(CAT.products)
    inverted = Profile("dry", budget_min=500, budget_max=100)
    assert validate(inverted, CAT)
    assert recommend(CAT, inverted).ranked == []


def test_zero_width_budget_is_finite():
    price = next(iter(CAT.products.values())).effective_price
    u = Profile("dry", budget_min=price, budget_max=price)
    res = recommend(CAT, u)
    assert res.ranked
    assert all(s.parts["b"] == 1.0 for s in res.ranked)


def test_small_category_face_oil():
    assert CAT.categories["Face oil"] == 2
    u = Profile("dry", category="Face oil", budget_max=5000)
    res = recommend(CAT, u, explain_top=LIMIT)
    check_invariants(u, res)
    assert len(res.ranked) == 2
    u = Profile("dry", category="Face oil", budget_max=5000,
                avoid_families=["fragrance", "essential_oils"])
    res = recommend(CAT, u)
    check_invariants(u, res)
    assert len(res.ranked) <= 2


def test_weights_renormalise_when_components_blank():
    p = next(iter(CAT.products.values()))
    cases = [
        (Profile("unsure", budget_min=0, budget_max=0), {"k", "b"}),
        (Profile("oily", budget_max=5000), {"k", "b"}),
        (Profile("oily", concerns=["acne"], budget_max=5000), {"c", "k", "b"}),
        (Profile("oily", prefer_ingredients=[KEYS[0]], budget_max=5000), {"i", "k", "b"}),
        (Profile("oily", concerns=["acne"], prefer_ingredients=[KEYS[0]], budget_max=5000),
         {"c", "i", "k", "b"}),
    ]
    for u, expect in cases:
        parts = component_scores(p, u, CAT)
        assert set(parts) == expect
        w = sum(DEFAULT_WEIGHTS[k] for k in parts)
        manual = sum(DEFAULT_WEIGHTS[k] * v for k, v in parts.items()) / w
        assert combine(parts) == pytest.approx(manual)
        assert combine(dict.fromkeys(parts, 1.0)) == pytest.approx(1.0)
        assert combine(dict.fromkeys(parts, 0.0)) == 0.0
    assert combine({}) == 0.0


def test_skin_type_unsure_is_neutral():
    u = Profile("unsure", budget_max=5000)
    for p in CAT.products.values():
        assert component_scores(p, u, CAT)["k"] == 0.5


def test_any_price_budget_full_range_scores():
    u = Profile("normal", budget_min=0, budget_max=100000)
    res = recommend(CAT, u)
    assert res.eligible_count == len(CAT.products)
    assert all(0 <= s.score <= 1 for s in res.ranked)


def test_exhaustive_small_grid():
    cells = itertools.product(["oily", "unsure"], ["Serum", "Face oil", "any"],
                              [[], ["acne"], ["dryness", "sun"]],
                              [[], ["fragrance"], FAMILIES[:6]], [(0, 300), (200, 1600)])
    for skin, cat, concerns, fams, (lo, hi) in cells:
        u = Profile(skin, category=cat, concerns=concerns, avoid_families=fams,
                    budget_min=lo, budget_max=hi)
        check_invariants(u, recommend(CAT, u, explain_top=LIMIT))


def test_prefer_and_avoid_clash_rejected():
    u = Profile("oily", avoid_ingredients=[KEYS[0]], prefer_ingredients=[KEYS[0]])
    assert validate(u, CAT)


def test_non_finite_budget_rejected():
    assert validate(Profile("oily", budget_max=float("nan")), CAT)
    assert validate(Profile("oily", budget_max=float("inf")), CAT)


def test_unknown_avoid_key_still_counts_as_a_restriction():
    u = Profile("oily", avoid_ingredients=["no-such-key"], budget_max=5000)
    res = recommend(CAT, u)
    assert all(s.product.has_full_list for s in res.ranked)


def test_avoided_ingredient_written_as_unmatched_token_is_excluded():
    def squash(t):
        return "".join(ch for ch in t.lower() if ch.isalnum())

    checked = 0
    for ing in CAT.ingredients.values():
        names = {squash(ing.key), squash(ing.name)}
        carriers = [p for p in CAT.products.values()
                    if p.has_full_list and names & {squash(t) for t in p.unmatched}]
        if not carriers:
            continue
        checked += 1
        u = Profile("oily", avoid_ingredients=[ing.key], budget_max=5000)
        ids = {s.product.id for s in recommend(CAT, u).ranked}
        assert not ids & {p.id for p in carriers}, ing.key
    assert checked
