"""
Evaluation of the recommender on the predefined personas (report section 4.5).

Relevance labels, in order of preference:
  1. eval/labels.csv (persona_id, product_id, relevant = 0/1/2), graded by a person. Build the
     pool to label with  python eval/build_label_pool.py  and fill eval/labels_todo.csv.
  2. Otherwise the brands' own store concern tags (a product is relevant, grade 1, when its tags
     include one of the persona's concerns). These are marketing tags, so they are weak labels;
     the scorer never reads them.

Metrics (K = 5): Precision@K, standard Recall@K (hits / all relevant eligible products), the
older "capped recall" (hits / min(K, relevant)), and graded NDCG@K with gain 2^rel - 1.
Personas with fewer than K eligible products, or with no relevant eligible product, are left
out of the ranking averages and listed separately.

The constraint check is independent of the recommender: it never reads p.families or the
pipeline's classifiers. It re-derives restricted families from the ingredients table (per
matched ingredient) plus its own keyword rules over the matched names and the raw unmatched
tokens stored on each product.

Run from the repository root:  python eval/run_eval.py
Writes report/evaluation.md and report/evaluation.json.
"""

from __future__ import annotations

import csv
import json
import math
import random
import re
import sys
from datetime import date
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.catalogue import get_catalogue  # noqa: E402
from backend.app.recommender import (  # noqa: E402
    DEFAULT_WEIGHTS,
    Profile,
    component_scores,
    exclusion_reason,
    recommend,
)

K = 5
MIN_ELIGIBLE = K
LABELS_PATH = ROOT / "eval" / "labels.csv"
RANDOM_SEEDS = range(1, 31)


def load_personas() -> list[tuple[dict, Profile]]:
    raw = json.loads((ROOT / "eval" / "personas.json").read_text(encoding="utf-8"))
    return [(r, Profile(skin_type=r["skinType"], sensitivity=r["sensitivity"],
                        concerns=r["concerns"], category=r["category"],
                        budget_min=r["budgetMin"], budget_max=r["budgetMax"],
                        avoid_families=r["avoidFamilies"],
                        avoid_ingredients=r["avoidIngredients"],
                        prefer_ingredients=r["preferIngredients"])) for r in raw]


def eligible_products(cat, u: Profile) -> list:
    return [p for p in cat.products.values() if not exclusion_reason(p, u, cat)]


# --------------------------------------------------------------------------- labels
class Labels:
    """Relevance grades. `grade(persona_id, product, profile)` returns 0, 1 or 2."""

    def __init__(self, source: str, graded: dict[tuple[str, str], int] | None = None):
        self.source = source            # "human" | "store_tags"
        self.graded = graded or {}

    @property
    def is_human(self) -> bool:
        return self.source == "human"

    def grade(self, persona_id: str, p, u: Profile) -> int:
        if self.is_human:
            # Unjudged products count as not relevant (standard pooled evaluation).
            return self.graded.get((persona_id, p.id), 0)
        return 1 if any(c in u.concerns for c in p.retailer_good_for) else 0

    def judged(self, persona_id: str, p) -> bool:
        return not self.is_human or (persona_id, p.id) in self.graded

    def describe(self) -> str:
        if self.is_human:
            return (f"graded human labels from `eval/labels.csv` ({len(self.graded)} judgements, "
                    "0/1/2; unjudged products count as 0)")
        return ("weak labels from the brands' own store concern tags (binary; "
                "`eval/labels.csv` not found)")


def load_labels(path: Path = LABELS_PATH) -> Labels:
    if not path.exists():
        return Labels("store_tags")
    graded = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            rel = (row.get("relevant") or "").strip()
            if rel == "":
                continue
            v = int(float(rel))
            if v not in (0, 1, 2):
                raise ValueError(f"{path}: relevant must be 0, 1 or 2, got {rel!r}")
            graded[(row["persona_id"].strip(), row["product_id"].strip())] = v
    if not graded:
        return Labels("store_tags")
    return Labels("human", graded)


# --------------------------------------------------------------------------- independent check
# Own keyword rules, deliberately written here and not imported from pipeline/reference.py, so
# that a bug in the pipeline's classifier cannot hide itself from the evaluation.
_CLAIM = re.compile(r"\bfree\s+(from|of)\b[^,.;]*|[\w-]+[\s-]+free\b")
_EO_PLANTS = (r"rose|lavender|lavandula|tea tree|melaleuca|eucalyptus|peppermint|spearmint|mint|"
              r"mentha|lemon|lemongrass|lime|orange|citrus|mandarin|grapefruit|bergamot|neroli|"
              r"rosemary|rosmarinus|geranium|pelargonium|ylang|cananga|jasmine|jasminum|"
              r"chamomile|patchouli|sandalwood|santalum|clove|cinnamon|frankincense|boswellia|"
              r"cedarwood|juniper|basil|ocimum|thyme|citronella|vetiver|sage|salvia|fennel|"
              r"cypress|tulsi|ginger")
_EO = re.compile(rf"\b({_EO_PLANTS})\b[^,;]{{0,40}}?\boil\b|\bessential oils?\b")
_CARRIER = re.compile(r"\b(seed|kernel|nut|fruit|hip|germ)\s+oil\b")
_ALLERGENS = (
    "amyl cinnamal", "amylcinnamyl alcohol", "anise alcohol", "benzyl alcohol", "benzyl benzoate",
    "benzyl cinnamate", "benzyl salicylate", "cinnamal", "cinnamyl alcohol", "citral",
    "citronellol", "coumarin", "eugenol", "farnesol", "geraniol", "hexyl cinnamal",
    "hydroxycitronellal", "isoeugenol", "isomethyl ionone", "butylphenyl methylpropional",
    "limonene", "linalool", "methyl 2-octynoate", "evernia prunastri", "evernia furfuracea",
    "lyral")
KEYWORD_RULES: dict[str, re.Pattern] = {
    "fragrance": re.compile(r"fragrance|parfum|perfume|\baroma\b"),
    "parabens": re.compile(r"paraben"),
    "sulfates": re.compile(r"(lauryl|laureth|myreth|coco|cetearyl|trideceth)[\s-]*sulph?ate"),
    "drying_alcohol": re.compile(r"alcohol denat|denatured (ethyl )?alcohol|\bsd alcohol|"
                                 r"isopropyl alcohol|\bethanol\b|ethyl alcohol|^alcohol$"),
    "silicones": re.compile(r"methicone|siloxane|dimethiconol|silsesquioxane"),
    "chemical_filters": re.compile(
        r"avobenzone|butyl methoxydibenzoylmethane|oxybenzone|benzophenone|octinoxate|"
        r"ethylhexyl methoxycinnamate|octisalate|ethylhexyl salicylate|homosalate|octocrylene|"
        r"ensulizole|phenylbenzimidazole|bemotrizinol|bis-ethylhexyloxyphenol|"
        r"ethylhexyl triazone|diethylamino hydroxybenzoyl|methylene bis-benzotriazolyl|"
        r"drometrizole|terephthalylidene|polysilicone-15|tinosorb|uvinul"),
    "pregnancy_caution": re.compile(r"retin(ol|al|oic|yl)|tretinoin|adapalene|hydroquinone|"
                                    r"salicylic acid|arbutin"),
}
# comedogenic and fungal_acne are ratings from the reference data, not name patterns, so the
# check relies on the ingredients table for those two.


def keyword_families(token: str) -> set[str]:
    t = _CLAIM.sub(" ", token.lower()).strip()
    out = {f for f, rx in KEYWORD_RULES.items() if rx.search(t)}
    if any(not _CARRIER.search(m.group(0)) for m in _EO.finditer(t)):
        out.add("essential_oils")
    if any(a in t for a in _ALLERGENS):
        out.add("fragrance_allergens")
    return out


def evidence_families(p, cat) -> set[str]:
    """Restricted families from raw evidence only: the ingredients table's family list for each
    matched ingredient, plus keyword rules over the matched names and the unmatched tokens."""
    fams: set[str] = set()
    for i in p.ingredient_ids:
        ing = cat.ingredients[i]
        fams.update(ing.families)
        fams |= keyword_families(ing.key) | keyword_families(ing.name)
    for t in p.unmatched:
        fams |= keyword_families(t)
    return fams


def _mentions(token: str, name: str) -> bool:
    return re.search(rf"(?<![a-z]){re.escape(name.lower())}(?![a-z])", token.lower()) is not None


def violations(p, u: Profile, cat) -> list[str]:
    """Independent check of the hard constraints for one recommended product."""
    v = []
    if u.category != "any" and p.category != u.category:
        v.append("category")
    if not (u.budget_min <= p.effective_price <= u.budget_max):
        v.append("budget")
    if u.avoid_families or u.avoid_ingredients:
        # Same contract as the filter: restrictions need a full ingredient list to be checked.
        if not p.has_full_list:
            v.append("unverifiable")
        if evidence_families(p, cat).intersection(u.avoid_families):
            v.append("family")
        names = [cat.ingredients[i].key for i in p.ingredient_ids] + \
                [cat.ingredients[i].name for i in p.ingredient_ids] + list(p.unmatched)
        if any(_mentions(t, a) for a in u.avoid_ingredients for t in names):
            v.append("ingredient")
    return v


# --------------------------------------------------------------------------- metrics
def gain(rel: int) -> float:
    return 2 ** rel - 1


def metrics(ranked: list, grades: dict[str, int], k: int = K) -> dict:
    """grades: product id -> relevance grade for every eligible product of the persona."""
    top = [grades.get(p.id, 0) for p in ranked[:k]]
    hits = sum(r > 0 for r in top)
    total_rel = sum(r > 0 for r in grades.values())
    dcg = sum(gain(r) / math.log2(i + 2) for i, r in enumerate(top))
    ideal_gains = sorted((gain(r) for r in grades.values()), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal_gains))
    return {"p": hits / k if ranked else 0.0,
            "r": hits / total_rel if total_rel else 0.0,
            "r_capped": hits / min(k, total_rel) if total_rel else 0.0,
            "ndcg": dcg / idcg if idcg else 0.0}


METRIC_KEYS = ("p", "r", "r_capped", "ndcg")


def avg(ms: list[dict]) -> dict:
    return {k: mean(m[k] for m in ms) if ms else 0.0 for k in METRIC_KEYS}


def paired_test(a: list[float], b: list[float], *, iters: int = 20000, seed: int = 0) -> dict:
    """Paired comparison a vs b: mean difference, wins/ties/losses and a two-sided sign-flip
    permutation p-value (exact when n <= 16)."""
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    if n == 0:
        return {"n": 0, "mean_diff": 0.0, "wins": 0, "ties": 0, "losses": 0, "p_value": 1.0}
    obs = abs(sum(d))
    nz = [x for x in d if abs(x) > 1e-12]
    if not nz:
        p = 1.0
    elif len(nz) <= 16:
        cnt = 0
        for mask in range(1 << len(nz)):
            s = sum(x if mask >> j & 1 else -x for j, x in enumerate(nz))
            cnt += abs(s) >= obs - 1e-12
        p = cnt / (1 << len(nz))
    else:
        rng = random.Random(seed)
        cnt = sum(abs(sum(x if rng.random() < 0.5 else -x for x in nz)) >= obs - 1e-12
                  for _ in range(iters))
        p = (cnt + 1) / (iters + 1)
    return {"n": n, "mean_diff": mean(d), "wins": sum(x > 1e-12 for x in d),
            "ties": sum(abs(x) <= 1e-12 for x in d), "losses": sum(x < -1e-12 for x in d),
            "p_value": p}


# --------------------------------------------------------------------------- explanations
_BOILERPLATE = (re.compile(r"budget\.$"), re.compile(r"% off the MRP"))


def substantive(reasons: list[str]) -> list[str]:
    """Reasons other than the price/budget line and the discount line."""
    return [r for r in reasons if not any(rx.search(r) for rx in _BOILERPLATE)]


# --------------------------------------------------------------------------- rankings
def rank_methods(cat, u: Profile, eligible: list) -> dict[str, list]:
    """Full rankings (eligible products only) for each method; random is a list of rankings."""
    out = {
        "ours": [s.product for s in recommend(cat, u).ranked],
        "popularity": sorted(eligible, key=lambda p: p.featured_rank),
        "cheapest": sorted(eligible, key=lambda p: p.effective_price),
    }
    rnd = []
    for seed in RANDOM_SEEDS:
        shuffled = eligible[:]
        random.Random(seed).shuffle(shuffled)
        rnd.append(shuffled)
    out["random"] = rnd
    for name, key in (("noC", "c"), ("noI", "i"), ("noK", "k"), ("noB", "b")):
        w = {**DEFAULT_WEIGHTS, key: 0}
        out[name] = [s.product for s in recommend(cat, u, weights=w).ranked]
    return out


METHOD_NAMES = {
    "ours": "Constraints first + weighted score (this project)",
    "popularity": "Brand stores' featured order among eligible products",
    "cheapest": "Cheapest among eligible products",
    "random": f"Random among eligible products (mean of {len(RANDOM_SEEDS)} seeds)",
    "noC": "Ablation: without concern match C",
    "noI": "Ablation: without preferred-ingredient match I",
    "noK": "Ablation: without skin-type fit K",
    "noB": "Ablation: without budget fit B",
}
COMPONENT = {"noC": "concern match C", "noI": "preferred-ingredient match I",
             "noK": "skin-type fit K", "noB": "budget fit B"}


def evaluate(cat=None, labels: Labels | None = None) -> dict:
    cat = cat or get_catalogue()
    labels = labels or load_labels()
    personas = load_personas()
    per_method: dict[str, list[dict]] = {k: [] for k in METHOD_NAMES}
    per_persona, excluded, jaccards = [], [], []
    viol_rows, naive_rows = [], []
    reason_counts = []
    unjudged_top = 0
    diag = []   # per eligible product: label vs. the C and B components

    for raw, u in personas:
        pid = raw["id"]
        eligible = eligible_products(cat, u)
        grades = {p.id: labels.grade(pid, p, u) for p in eligible}
        total_rel = sum(g > 0 for g in grades.values())
        res = recommend(cat, u, explain_top=K)
        top = res.ranked[:K]

        for s in top:
            viol_rows.append({"persona": pid, "product": f"{s.product.brand} — {s.product.name}",
                              "violations": violations(s.product, u, cat)})
            reason_counts.append(len(substantive(s.reasons)))
            unjudged_top += not labels.judged(pid, s.product)
        naive = sorted((p for p in cat.products.values()
                        if u.category == "any" or p.category == u.category),
                       key=lambda p: p.featured_rank)[:K]
        for p in naive:
            naive_rows.append({"persona": pid, "violations": violations(p, u, cat)})

        rankings = rank_methods(cat, u, eligible)
        ms = {}
        for name, r in rankings.items():
            ms[name] = avg([metrics(x, grades) for x in r]) if name == "random" else \
                metrics(r, grades)

        base = {s.product.id for s in top}
        for key in DEFAULT_WEIGHTS:
            for d in (-0.1, 0.1):
                w = {**DEFAULT_WEIGHTS, key: max(0.0, DEFAULT_WEIGHTS[key] + d)}
                ids = {s.product.id for s in recommend(cat, u, weights=w).ranked[:K]}
                union = ids | base
                jaccards.append(len(ids & base) / len(union) if union else 1.0)

        for p in eligible:
            parts = component_scores(p, u, cat)
            diag.append({"persona": pid, "rel": grades[p.id] > 0, "c": parts.get("c"),
                         "b": parts["b"]})

        row = {"id": pid, "label": raw["label"], "eligible": len(eligible),
               "relevant": total_rel, **ms["ours"], "methods": ms,
               "top": [f"{s.product.brand} — {s.product.name}" for s in top]}
        if len(eligible) < MIN_ELIGIBLE or total_rel == 0:
            row["excluded_because"] = (f"fewer than {MIN_ELIGIBLE} eligible products"
                                       if len(eligible) < MIN_ELIGIBLE
                                       else "no relevant eligible product")
            excluded.append(row)
        else:
            for name in METHOD_NAMES:
                per_method[name].append(ms[name])
        per_persona.append(row)

    included = [r for r in per_persona if "excluded_because" not in r]
    summary = {k: avg(v) for k, v in per_method.items()}
    ours_ndcg = [r["methods"]["ours"]["ndcg"] for r in included]
    tests = {k: paired_test(ours_ndcg, [r["methods"][k]["ndcg"] for r in included])
             for k in METHOD_NAMES if k != "ours"}

    def rate(rows, kind=None):
        bad = [r for r in rows if (r["violations"] if kind is None else kind in r["violations"])]
        return len(bad) / len(rows) if rows else 0.0, len(bad)

    vtypes = ("category", "budget", "unverifiable", "family", "ingredient")
    inc_ids = {r["id"] for r in included}

    def comp_mean(key, rel):
        xs = [d[key] for d in diag if d["persona"] in inc_ids and d["rel"] == rel
              and d[key] is not None]
        return mean(xs) if xs else None

    label_vs_components = {k: {"relevant": comp_mean(k, True), "not_relevant": comp_mean(k, False)}
                           for k in ("c", "b")}
    return {
        "label_vs_components": label_vs_components,
        "generated": date.today().isoformat(), "personas": len(personas), "k": K,
        "label_source": labels.source, "label_description": labels.describe(),
        "unjudged_in_top_k": unjudged_top if labels.is_human else None,
        "min_eligible": MIN_ELIGIBLE,
        "included_personas": [r["id"] for r in included],
        "excluded_personas": [{"id": r["id"], "label": r["label"], "eligible": r["eligible"],
                               "relevant": r["relevant"], "why": r["excluded_because"]}
                              for r in excluded],
        "summary": summary, "paired_vs_ours_ndcg": tests,
        "violation_rate": rate(viol_rows)[0], "violations": rate(viol_rows)[1],
        "checked": len(viol_rows),
        "violation_by_type": {t: rate(viol_rows, t)[1] for t in vtypes},
        "violating_products": [r for r in viol_rows if r["violations"]],
        "naive_violation_rate": rate(naive_rows)[0], "naive_violations": rate(naive_rows)[1],
        "naive_checked": len(naive_rows),
        "naive_violation_by_type": {t: rate(naive_rows, t)[1] for t in vtypes},
        "explanation_coverage": (sum(c >= 3 for c in reason_counts) / len(reason_counts)
                                 if reason_counts else 0.0),
        "explanation_coverage_2": (sum(c >= 2 for c in reason_counts) / len(reason_counts)
                                   if reason_counts else 0.0),
        "explanation_mean_substantive": mean(reason_counts) if reason_counts else 0.0,
        "explained_products": len(reason_counts),
        "weight_sensitivity_jaccard": mean(jaccards) if jaccards else 1.0,
        "per_persona": per_persona,
    }


# --------------------------------------------------------------------------- report
def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _p(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def discussion(out: dict) -> list[str]:
    """Interpretation written from the numbers, with wording that follows them."""
    s, t = out["summary"], out["paired_vs_ours_ndcg"]
    inc = [r for r in out["per_persona"] if "excluded_because" not in r]
    n = len(inc)
    lines = ["## Discussion", ""]
    if n == 0:
        return lines + ["No persona has enough eligible and relevant products to rank, so the "
                        "ranking metrics say nothing yet.", ""]
    human = out["label_source"] == "human"
    ours = s["ours"]["ndcg"]
    pools = [r["eligible"] for r in inc]
    rel_share = [r["relevant"] / r["eligible"] for r in inc]
    lines.append(
        f"**Labels.** These results use {out['label_description']}. " +
        ("They are human judgements, but only over a pooled set of candidates, so a relevant "
         "product outside the pool counts as not relevant." if human else
         "A store tag says what a brand markets a product for, not whether its ingredients "
         "address the concern, so the labels are weak and partly disagree with what the scorer "
         "measures by design. Read every difference below as provisional until "
         "`eval/labels.csv` is filled in."))
    lines.append("")
    lines.append(
        f"**Small pools.** {n} of {out['personas']} personas are ranked (the rest are listed "
        f"above). Their eligible pools have a median of {median(pools):.0f} products "
        f"(smallest {min(pools)}), and a median of {pct(median(rel_share))} of each pool is "
        "labelled relevant. " +
        (f"With that many relevant products a random order already reaches NDCG@{K} = "
         f"{s['random']['ndcg']:.3f}; that is the floor to judge the other methods against."
         if median(rel_share) >= 0.3 else
         "Relevant products are a minority of most pools, so ranking order matters.") +
        f" With {n} personas, one persona moves a mean by up to {1 / n:.2f}.")
    lines.append("")

    beats = [k for k in ("popularity", "cheapest", "random") if s["ours"]["ndcg"] > s[k]["ndcg"]]
    sig = [k for k in beats if t[k]["p_value"] < 0.05]
    base_txt = ", ".join(
        f"{METHOD_NAMES[k].split(' among')[0].lower()} ({s[k]['ndcg']:.3f}; "
        f"{t[k]['wins']}/{t[k]['ties']}/{t[k]['losses']} win/tie/loss, {_p(t[k]['p_value'])})"
        for k in ("popularity", "cheapest", "random"))
    if len(beats) == 3 and len(sig) == 3:
        verdict = "beats all three baselines, and each gap holds up in a paired sign-flip test"
    elif len(beats) == 3:
        verdict = ("is ahead of all three baselines on average, but " +
                   ("none" if not sig else f"only {len(sig)}") +
                   " of the gaps are significant in a paired sign-flip test (p < 0.05)")
    elif beats:
        verdict = f"is ahead of {len(beats)} of the 3 baselines only"
    else:
        verdict = "does not beat any baseline"
    lines.append(f"**Against baselines.** The full model (NDCG@{K} = {ours:.3f}) {verdict}: "
                 f"{base_txt}.")
    lines.append("")

    comp = []
    for k in ("noC", "noI", "noK", "noB"):
        d = s[k]["ndcg"] - ours
        p = t[k]["p_value"]
        if abs(d) < 0.01 or t[k]["wins"] + t[k]["losses"] == 0:
            eff = "makes no measurable difference"
        elif d < 0:
            eff = f"helps: removing it lowers NDCG by {-d:.3f}"
        else:
            eff = f"hurts against these labels: removing it raises NDCG by {d:.3f}"
        changed = t[k]["wins"] + t[k]["losses"]
        comp.append((k, d, p, eff, changed))
    lines.append("**Ablations.** Removing one score component at a time:")
    lines.append("")
    for k, d, p, eff, changed in comp:
        lines.append(f"- {COMPONENT[k]} {eff} ({_p(p)}; NDCG@{K} changes for {changed} of "
                     f"{n} personas).")
    lines.append("")
    hurt = [k for k, d, p, *_ in comp if d >= 0.01]
    hurt_sig = [k for k, d, p, *_ in comp if d >= 0.01 and p < 0.05]
    helps_sig = [k for k, d, p, *_ in comp if d <= -0.01 and p < 0.05]
    if hurt:
        names = " and ".join(COMPONENT[k] for k in hurt)
        txt = f"Dropping {names} scores higher than the full model. "
        if not hurt_sig:
            txt += ("None of these gaps is significant at p < 0.05, so with this few personas "
                    "they are as consistent with noise as with a real effect. ")
        else:
            txt += (f"For {' and '.join(COMPONENT[k] for k in hurt_sig)} the gap is significant, "
                    "so it is more than noise. ")
        lc = out["label_vs_components"]
        cr, cn = lc["c"]["relevant"], lc["c"]["not_relevant"]
        if "noC" in hurt and cr is not None and cn is not None:
            txt += (f"Among eligible products, the concern score C averages {cr:.2f} for "
                    f"labelled-relevant products and {cn:.2f} for the rest, " +
                    ("so C barely separates what the labels call relevant and mostly adds "
                     "ordering noise against them. " if cr - cn < 0.1 else
                     "so C does point the same way as the labels on average; its cost in the "
                     "ablation comes from the order inside the top few. ") +
                    ("C reads ingredient evidence while these labels are concern tags, so some "
                     "disagreement is expected. " if not human else ""))
        br, bn = lc["b"]["relevant"], lc["b"]["not_relevant"]
        if "noB" in hurt and br is not None and bn is not None:
            txt += (f"The budget score B (higher = cheaper within the budget) averages {br:.2f} "
                    f"for relevant products and {bn:.2f} for the rest, " +
                    ("so relevant products tend to be pricier and B, which favours cheaper "
                     "ones, works against these labels. " if br < bn - 0.02 else
                     "so price does not clearly conflict with the labels and the gap is more "
                     "likely noise. "))
        txt += ("Do not retune the weights on these labels: see `eval/weights_report.md`, "
                "and repeat the ablation once human labels exist.")
        lines.append(txt)
        lines.append("")
    if helps_sig:
        lines.append(f"The clearest evidence that a component matters is for "
                     f"{' and '.join(COMPONENT[k] for k in helps_sig)} (p < 0.05).")
        lines.append("")
    else:
        drops = sorted((c for c in comp if c[1] <= -0.01), key=lambda c: c[1])
        if drops:
            k, d, p, *_ = drops[0]
            lines.append(f"The largest drop comes from removing {COMPONENT[k]} (NDCG {d:+.3f}, "
                         f"{_p(p)}): a hint that it matters, but not significant with {n} "
                         "personas.")
            lines.append("")
    j = out["weight_sensitivity_jaccard"]
    lines.append(
        f"**Weight sensitivity.** Moving any one weight by ±0.1 keeps a mean top-{K} Jaccard "
        f"overlap of {j:.3f}. " +
        ("The ranking is driven mainly by the hard filters and by which components are present; "
         "the exact weights matter little at this scale." if j >= 0.9 else
         "The exact weights do change the top results, so they are worth tuning once the labels "
         "are trustworthy."))
    lines.append("")
    vr = out["violation_rate"]
    lines.append(
        f"**Constraints.** The independent check finds {out['violations']} of {out['checked']} "
        f"recommended products ({pct(vr)}) breaking a hard rule" +
        (", against " if vr < out["naive_violation_rate"] else ", compared with ") +
        f"{pct(out['naive_violation_rate'])} for the unfiltered featured list. " +
        ("The filtering objective is met on these personas." if vr == 0 else
         "Each case is listed under the constraint table and must be fixed in the pipeline or "
         "the filter before this result can be claimed."))
    lines.append("")
    return lines


def render(out: dict) -> str:
    s = out["summary"]
    inc = out["included_personas"]
    vt, nvt = out["violation_by_type"], out["naive_violation_by_type"]
    md = [
        "# Evaluation — recommender on predefined personas", "",
        f"Generated by `eval/run_eval.py` on {out['generated']}. {out['personas']} personas, "
        f"K = {K}.", "",
        f"**Relevance labels used: {out['label_source']}** — {out['label_description']}. "
        "The scorer never reads the labels.", "",
    ]
    if out["unjudged_in_top_k"]:
        md += [f"{out['unjudged_in_top_k']} recommended products are unjudged in "
               "`eval/labels.csv` (counted as not relevant); rebuild the pool with "
               "`python eval/build_label_pool.py` and label them.", ""]
    md += [
        "## Constraint filtering (O4)", "",
        "| Check | Result |", "|---|---|",
        f"| Constraint violation rate, this project (top {K}) | **{pct(out['violation_rate'])}** "
        f"({out['violations']} of {out['checked']}) |",
        f"| Violation rate, naive featured list without filters | "
        f"{pct(out['naive_violation_rate'])} ({out['naive_violations']} of "
        f"{out['naive_checked']}) |", "",
        "| Violation type | This project | Naive featured list |", "|---|---|---|",
        *[f"| {k} | {vt[k]} | {nvt[k]} |" for k in vt], "",
        "The check is independent of the recommender. It does not read the product's stored",
        "families or reuse the pipeline's classifiers: it re-derives restricted families from the",
        "ingredients table for each matched ingredient, plus its own keyword rules (in",
        "`eval/run_eval.py`) over the matched names and the raw unmatched label tokens. A product",
        "with restrictions but no full ingredient list counts as `unverifiable`, the same contract",
        "the filter uses. A product can break more than one rule.", "",
    ]
    if out["violating_products"]:
        md += ["Violating recommendations:", "", "| Persona | Product | Violations |",
               "|---|---|---|",
               *[f"| {r['persona']} | {r['product'].replace('|', '/')} | "
                 f"{', '.join(r['violations'])} |" for r in out["violating_products"]], ""]
    md += [
        "## Ranking quality (O5)", "",
        f"Averages over the {len(inc)} personas with at least {out['min_eligible']} eligible "
        "products and at least one relevant one. Recall is standard Recall@K (hits ÷ all",
        "relevant eligible products); capped recall divides by min(K, relevant) instead, as the",
        "earlier report did. NDCG uses gain 2^rel − 1.", "",
        f"| Method | Precision@{K} | Recall@{K} | Capped recall@{K} | NDCG@{K} |",
        "|---|---|---|---|---|",
        *[f"| {METHOD_NAMES[k]} | {s[k]['p']:.3f} | {s[k]['r']:.3f} | {s[k]['r_capped']:.3f} | "
          f"{s[k]['ndcg']:.3f} |" for k in METHOD_NAMES], "",
        f"Paired comparison of NDCG@{K} per persona, this project minus each method "
        "(two-sided sign-flip permutation test):", "",
        "| Method | Mean difference | Win / tie / loss | p-value |", "|---|---|---|---|",
        *[f"| {METHOD_NAMES[k]} | {v['mean_diff']:+.3f} | {v['wins']} / {v['ties']} / "
          f"{v['losses']} | {v['p_value']:.3f} |" for k, v in out["paired_vs_ours_ndcg"].items()],
        "",
        f"Weight sensitivity: moving any one weight by ±0.1 keeps a mean top-{K} Jaccard overlap",
        f"of **{out['weight_sensitivity_jaccard']:.3f}** with the default ranking.", "",
        "### Personas left out of the ranking averages", "",
    ]
    if out["excluded_personas"]:
        md += ["With fewer than K eligible products every method returns nearly the same set, "
               "and with no relevant product the metrics are undefined, so these personas would "
               "only add noise to the averages. Their filtering results still count above.", "",
               "| ID | Persona | Eligible | Relevant | Why |", "|---|---|---|---|---|",
               *[f"| {r['id']} | {r['label']} | {r['eligible']} | {r['relevant']} | {r['why']} |"
                 for r in out["excluded_personas"]], ""]
    else:
        md += ["None.", ""]
    md += [
        "## Explanations (O6)", "",
        f"{pct(out['explanation_coverage'])} of the {out['explained_products']} recommended "
        "products show at least three substantive plain-language reasons "
        f"({pct(out['explanation_coverage_2'])} show at least two; mean "
        f"{out['explanation_mean_substantive']:.2f}). The price/budget line and the discount "
        "line are not counted, because every product gets them.", "",
        *discussion(out),
        "## Per persona", "",
        f"| ID | Persona | Eligible | Relevant | P@{K} | R@{K} | NDCG@{K} | In averages | "
        "Top result |", "|---|---|---|---|---|---|---|---|---|",
        *[f"| {r['id']} | {r['label']} | {r['eligible']} | {r['relevant']} | {r['p']:.3f} | "
          f"{r['r']:.3f} | {r['ndcg']:.3f} | {'no' if 'excluded_because' in r else 'yes'} | "
          f"{(r['top'][0] if r['top'] else '—').replace('|', '/')} |"
          for r in out["per_persona"]], "",
    ]
    return "\n".join(md)


def main():
    out = evaluate()
    print(f"Relevance labels: {out['label_description']}")
    (ROOT / "report" / "evaluation.json").write_text(json.dumps(out, indent=1, ensure_ascii=False),
                                                     encoding="utf-8")
    (ROOT / "report" / "evaluation.md").write_text(render(out), encoding="utf-8")
    print(json.dumps({"labels": out["label_source"],
                      "summary": {k: {m: round(v, 3) for m, v in s.items()}
                                  for k, s in out["summary"].items()},
                      "violation_rate": out["violation_rate"],
                      "violation_by_type": out["violation_by_type"],
                      "naive": out["naive_violation_rate"],
                      "excluded": [r["id"] for r in out["excluded_personas"]],
                      "explanations": out["explanation_coverage"],
                      "jaccard": round(out["weight_sensitivity_jaccard"], 3)}, indent=1))


if __name__ == "__main__":
    main()
