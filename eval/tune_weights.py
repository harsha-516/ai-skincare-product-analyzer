"""
Weight tuning with leave-one-persona-out cross-validation (improvement plan T3.3).

Grid: every (c, i, k, b) on a 0.05 step that sums to 1 (1,771 weight vectors). For each held-out
persona, the weights with the best mean NDCG@5 on the other personas are chosen, then scored on
the held-out persona. The held-out NDCG of the tuned weights is compared, persona by persona,
with the default weights.

Only personas with at least 5 eligible products and one relevant product are used (the same
rule as eval/run_eval.py). Uses the same labels as run_eval.py: eval/labels.csv if present,
otherwise the weak store-tag labels.

This script never changes DEFAULT_WEIGHTS; it only reports.

Run from the repository root:  python eval/tune_weights.py
Writes eval/weights_report.md.
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from run_eval import (  # noqa: E402
    MIN_ELIGIBLE,
    K,
    eligible_products,
    load_labels,
    load_personas,
    metrics,
    paired_test,
)

from backend.app.catalogue import get_catalogue  # noqa: E402
from backend.app.recommender import DEFAULT_WEIGHTS, combine, component_scores, popularity  # noqa: E402

STEP = 20  # 1 / 0.05
KEYS = ("c", "i", "k", "b")
OUT = ROOT / "eval" / "weights_report.md"


def grid() -> list[dict[str, float]]:
    out = []
    for c in range(STEP + 1):
        for i in range(STEP + 1 - c):
            for k in range(STEP + 1 - c - i):
                b = STEP - c - i - k
                out.append({"c": c / STEP, "i": i / STEP, "k": k / STEP, "b": b / STEP})
    return out


def _dist(w: dict[str, float]) -> float:
    return sum(abs(w[x] - DEFAULT_WEIGHTS[x]) for x in KEYS)


def prepare(cat, labels):
    """Per usable persona: products in tie-break order, their parts, and relevance grades."""
    rows = []
    for raw, u in load_personas():
        eligible = eligible_products(cat, u)
        grades = {p.id: labels.grade(raw["id"], p, u) for p in eligible}
        if len(eligible) < MIN_ELIGIBLE or not any(g > 0 for g in grades.values()):
            continue
        # Same order as recommend(): score desc, then in stock, featured order, id.
        tie = sorted(eligible, key=lambda p: (not p.in_stock, -popularity(p), p.id))
        rows.append((raw["id"], tie, [component_scores(p, u, cat) for p in tie], grades))
    return rows


def ndcg_for(row, w) -> float:
    _, tie, parts, grades = row
    scores = [combine(pt, w) for pt in parts]
    order = sorted(range(len(tie)), key=lambda j: -scores[j])  # stable: keeps the tie order
    return metrics([tie[j] for j in order[:K]], grades)["ndcg"]


def best(ws, table, idx) -> int:
    """Index of the weights with the highest mean NDCG over personas `idx`; ties go to the
    weights closest to the defaults."""
    return max(range(len(ws)),
               key=lambda a: (round(mean(table[a][j] for j in idx), 12), -_dist(ws[a])))


def fmt(w: dict[str, float]) -> str:
    return "(" + ", ".join(f"{w[x]:.2f}" for x in KEYS) + ")"


def main():
    cat = get_catalogue()
    labels = load_labels()
    print(f"Relevance labels: {labels.describe()}")
    rows = prepare(cat, labels)
    ws = grid()
    n = len(rows)
    table = [[ndcg_for(r, w) for r in rows] for w in ws]
    default = [ndcg_for(r, DEFAULT_WEIGHTS) for r in rows]

    folds = []
    for h in range(n):
        train = [j for j in range(n) if j != h]
        a = best(ws, table, train)
        folds.append({"persona": rows[h][0], "weights": ws[a], "train": mean(table[a][j]
                      for j in train), "held_out": table[a][h], "default": default[h]})
    tuned_ho = [f["held_out"] for f in folds]
    test = paired_test(tuned_ho, default)
    a_all = best(ws, table, list(range(n)))
    in_sample = mean(table[a_all])
    train_gain = mean(f["train"] - mean(default[j] for j in range(n) if j != i)
                      for i, f in enumerate(folds))

    if n < 3:
        verdict = (f"Only {n} usable personas, so cross-validation cannot say anything. Keep the "
                   "default weights.")
    elif test["mean_diff"] > 0 and test["p_value"] < 0.05 and test["wins"] > test["losses"]:
        verdict = ("Tuning generalises: the tuned weights beat the defaults on held-out personas "
                   f"(mean {test['mean_diff']:+.3f} NDCG@{K}, {_p(test['p_value'])}).")
    elif test["mean_diff"] > 0:
        verdict = ("Tuning does not reliably generalise: the tuned weights are ahead on "
                   f"held-out personas by {test['mean_diff']:+.3f} NDCG@{K} on average, but the "
                   f"difference is not significant ({_p(test['p_value'])}; {test['wins']} wins, "
                   f"{test['losses']} losses). Keep the default weights.")
    else:
        verdict = ("Tuning does not generalise: on held-out personas the tuned weights do "
                   f"{'no better than' if abs(test['mean_diff']) < 1e-9 else 'worse than'} the "
                   f"defaults ({test['mean_diff']:+.3f} NDCG@{K}, {_p(test['p_value'])}). The "
                   "in-sample gain is overfitting to these personas. Keep the default weights.")
    if not labels.is_human:
        verdict += (" These are weak store-tag labels, so even a significant result here would "
                    "not justify changing the weights; rerun after `eval/labels.csv` exists.")

    chosen = Counter(fmt(f["weights"]) for f in folds)
    distinct = set(chosen)
    modal, modal_n = chosen.most_common(1)[0] if chosen else ("—", 0)
    md = [
        "# Weight tuning — leave-one-persona-out", "",
        f"Generated by `eval/tune_weights.py` on {date.today().isoformat()}.", "",
        f"**Relevance labels used: {labels.source}** — {labels.describe()}.", "",
        f"Grid: all (c, i, k, b) with step 0.05 summing to 1 ({len(ws)} vectors). Objective: "
        f"mean NDCG@{K}. Personas used: {n} (at least {MIN_ELIGIBLE} eligible products and one "
        f"relevant one): {', '.join(r[0] for r in rows)}.", "",
        "## Verdict", "", verdict, "",
        "## Held-out comparison", "",
        "| | NDCG@5 |", "|---|---|",
        f"| Default weights {fmt(DEFAULT_WEIGHTS)}, held-out mean | {mean(default):.3f} |",
        f"| Tuned weights (chosen without the held-out persona), held-out mean | "
        f"{mean(tuned_ho):.3f} |",
        f"| Paired difference, tuned − default | {test['mean_diff']:+.3f} |",
        f"| Wins / ties / losses for tuned | {test['wins']} / {test['ties']} / {test['losses']} |",
        f"| Two-sided sign-flip permutation p-value | {test['p_value']:.3f} |",
        f"| Mean training-set gain over default (in fold) | {train_gain:+.3f} |", "",
        f"Best weights on all {n} personas together (in-sample, optimistic): {fmt(ws[a_all])} "
        f"with mean NDCG@{K} {in_sample:.3f}, against {mean(default):.3f} for the defaults. "
        "The gap between the in-fold training gain and the held-out gain is the overfitting.", "",
        f"The folds chose {len(distinct)} different weight vector(s); the most common, "
        f"{modal}, was chosen in {modal_n} of {n} folds, so the choice is "
        + ("stable." if modal_n >= 0.75 * n else
           "unstable, another sign the data cannot pin the weights down."), "",
        "## Per fold", "",
        "| Held-out persona | Chosen (c, i, k, b) | Train NDCG | Held-out tuned | "
        "Held-out default |", "|---|---|---|---|---|",
        *[f"| {f['persona']} | {fmt(f['weights'])} | {f['train']:.3f} | {f['held_out']:.3f} | "
          f"{f['default']:.3f} |" for f in folds], "",
        "`DEFAULT_WEIGHTS` in `backend/app/recommender.py` is not changed by this script.", "",
    ]
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(verdict)
    print(f"default {mean(default):.3f}  tuned held-out {mean(tuned_ho):.3f}  "
          f"in-sample best {fmt(ws[a_all])} {in_sample:.3f}  p={test['p_value']:.3f}")


def _p(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


if __name__ == "__main__":
    main()
