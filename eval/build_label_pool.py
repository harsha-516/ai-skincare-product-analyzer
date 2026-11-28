"""
Build the pool of products for a person to label (improvement plan T3.1).

For each persona, the pool is the union of the top 10 eligible products from: this project,
the brand stores' featured order, cheapest first, and one random order (seed 1). Rows are
sorted by brand and name inside each persona, so the labeller cannot tell which method found
a product.

Writes eval/labels_todo.csv with an empty `relevant` column. A person fills it with
  2 = a strong fit for this persona, 1 = acceptable, 0 = not relevant
and saves the file as eval/labels.csv; eval/run_eval.py then uses those graded labels.
Labels already entered in eval/labels_todo.csv or eval/labels.csv are kept on a rebuild.

Run from the repository root:  python eval/build_label_pool.py
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from run_eval import LABELS_PATH, eligible_products, load_personas  # noqa: E402

from backend.app.catalogue import get_catalogue  # noqa: E402
from backend.app.recommender import recommend  # noqa: E402

POOL_DEPTH = 10
POOL_SEED = 1
TODO = ROOT / "eval" / "labels_todo.csv"
COLUMNS = ("persona_id", "persona_label", "product_id", "brand", "name", "category", "price",
           "key_actives", "completeness", "relevant")


def key_actives(p, cat, limit: int = 6) -> str:
    """The concern evidence the product is credited with (what the scorer sees)."""
    seen = []
    for ev in p.concern_evidence.values():
        for name in ev:
            if name not in seen:
                seen.append(name)
    return "; ".join(seen[:limit])


def existing_labels() -> dict[tuple[str, str], str]:
    out = {}
    for path in (TODO, LABELS_PATH):   # labels.csv wins over the todo file
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as fh:
                for r in csv.DictReader(fh):
                    if (r.get("relevant") or "").strip():
                        out[(r["persona_id"], r["product_id"])] = r["relevant"].strip()
    return out


def pool_for(cat, u, eligible) -> list:
    shuffled = eligible[:]
    random.Random(POOL_SEED).shuffle(shuffled)
    lists = ([s.product for s in recommend(cat, u).ranked[:POOL_DEPTH]],
             sorted(eligible, key=lambda p: p.featured_rank)[:POOL_DEPTH],
             sorted(eligible, key=lambda p: p.effective_price)[:POOL_DEPTH],
             shuffled[:POOL_DEPTH])
    pool = {p.id: p for lst in lists for p in lst}
    return sorted(pool.values(), key=lambda p: (p.brand, p.name, p.id))


def build(cat=None, out_path: Path = TODO) -> int:
    cat = cat or get_catalogue()
    keep = existing_labels()
    rows = []
    for raw, u in load_personas():
        for p in pool_for(cat, u, eligible_products(cat, u)):
            rows.append({"persona_id": raw["id"], "persona_label": raw["label"],
                         "product_id": p.id, "brand": p.brand, "name": p.name,
                         "category": p.category, "price": f"{p.effective_price:.0f}",
                         "key_actives": key_actives(p, cat), "completeness": p.completeness,
                         "relevant": keep.get((raw["id"], p.id), "")})
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def main():
    n = build()
    print(f"Wrote {n} rows to {TODO.relative_to(ROOT)}. Fill `relevant` with 0/1/2 and save "
          f"as {LABELS_PATH.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
