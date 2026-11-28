"""Merge per-brand Chrome collection files into data/manual/.

Parallel collection sessions (one per brand) write to data/manual/parts/<slug>_ingredients.csv,
<slug>_log.csv and <slug>_notes.md so they never write the same file at the same time. This
script appends their rows to data/manual/ingredients.csv and data/manual/chrome_log.csv
(skipping URLs already there), appends the notes to data/manual/chrome_progress.md, and prints
a check. Parts files are left in place; run it again any time, it only adds new URLs.

Run from the repository root:  python pipeline/merge_chrome_parts.py
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "data" / "manual"
PARTS = MANUAL / "parts"
ING = MANUAL / "ingredients.csv"
LOG = MANUAL / "chrome_log.csv"
TODO = MANUAL / "todo_ingredients.csv"
PROGRESS = MANUAL / "chrome_progress.md"
ING_COLS = ["url", "ingredients", "checked_by", "checked_on"]
LOG_COLS = ["url", "brand", "status", "note", "checked_on"]
STATUSES = {"found", "image_only", "not_found", "page_error", "blocked", "out_of_scope"}


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append(path: Path, cols: list[str], rows: list[dict]) -> None:
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def main() -> int:
    todo = {r["url"]: r["brand"] for r in read(TODO)}
    ing, log = read(ING), read(LOG)
    ing_urls, log_urls = {r["url"] for r in ing}, {r["url"] for r in log}
    problems: list[str] = []
    add_ing: list[dict] = []
    add_log: list[dict] = []

    for part in sorted(PARTS.glob("*_log.csv")):
        slug = part.name.removesuffix("_log.csv")
        p_log = read(part)
        p_ing = {r["url"]: r for r in read(PARTS / f"{slug}_ingredients.csv")}
        for r in p_log:
            url = r.get("url", "").strip()
            if url in log_urls:
                continue
            if url not in todo:
                problems.append(f"{slug}: url not in todo: {url}")
                continue
            if r.get("status") not in STATUSES:
                problems.append(f"{slug}: bad status {r.get('status')!r}: {url}")
                continue
            if r["status"] == "found":
                lst = p_ing.get(url)
                if not lst or not lst.get("ingredients", "").strip():
                    problems.append(f"{slug}: logged found but no list: {url}")
                    continue
                if url not in ing_urls:
                    add_ing.append(lst)
                    ing_urls.add(url)
            add_log.append(r)
            log_urls.add(url)
        for url in set(p_ing) - {r["url"] for r in p_log if r.get("status") == "found"}:
            problems.append(f"{slug}: list without a 'found' log row: {url}")

    append(ING, ING_COLS, add_ing)
    append(LOG, LOG_COLS, add_log)

    notes = []
    progress = PROGRESS.read_text(encoding="utf-8") if PROGRESS.exists() else ""
    for n in sorted(PARTS.glob("*_notes.md")):
        text = n.read_text(encoding="utf-8").strip()
        marker = f"<!-- merged {n.name} -->"
        if text and marker not in progress:
            notes.append(f"{marker}\n{text}\n")
    if notes:
        with PROGRESS.open("a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(notes))

    ing, log = read(ING), read(LOG)
    done = {r["url"] for r in log}
    print(f"added {len(add_ing)} lists, {len(add_log)} log rows")
    print(f"total lists {len(ing)}, logged {len(log)}, left {sum(u not in done for u in todo)}")
    per = Counter(todo[u] for u in todo if u not in done)
    print("left per brand:", dict(per) or "none")
    print("status:", dict(Counter(r["status"] for r in log)))
    dups = [u for u, c in Counter(r["url"] for r in ing).items() if c > 1]
    short = [r["url"] for r in ing if r["ingredients"].count(",") < 5]
    print("duplicates:", dups or "none")
    print("short lists (check by eye):", short or "none")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems or dups else 0


if __name__ == "__main__":
    sys.exit(main())
