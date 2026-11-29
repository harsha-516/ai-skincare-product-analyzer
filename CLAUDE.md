# CLAUDE.md — SkinAnalyzer

Ingredient-aware skincare recommender for India. FastAPI serves a read-only SQLite catalogue and a
vanilla-JS site; the recommender filters products that break the user's rules **before** scoring,
then ranks with `S = 0.35C + 0.25I + 0.20K + 0.20B` and explains each pick. Optional photo step
suggests acne / skin type with open-source models running in the browser. Full detail: `README.md`.

## Commands (run from the repo root)

```bash
pip install -r requirements-dev.txt          # server + pipeline + tests
uvicorn backend.app.main:app --reload        # site on http://localhost:8000, API docs /api/docs
python pipeline/build_data.py                # rebuild data/skincare.db, data/processed/, report/data_audit.md
python pipeline/merge_chrome_parts.py        # merge data/manual/parts/* into data/manual/
python eval/run_eval.py                      # report/evaluation.md|json
python eval/tune_weights.py                  # eval/weights_report.md
python -m pytest                             # must pass before every commit
ruff check .                                 # must pass before every commit (CI runs both)
```

ML only (Python 3.12, `requirements-ml.txt`, not needed by the site or CI):
`python -I ml/convert_models.py`, `python -I ml/evaluate_models.py [--check]`.

## Layout

- `backend/app/` — `catalogue.py` (loads DB once), `recommender.py` (filters → score → reasons), `main.py` (routes, static mount)
- `frontend/` — plain HTML/CSS/JS modules, no build step. `assets/js/image-check.js` (MediaPipe face + photo quality),
  `assets/js/skin-model.js` (transformers.js, int8 ONNX in `frontend/models/`)
- `pipeline/` — `fetch_brands.py`, `sources.py`, `build_data.py`, `reference.py`, `database.py`, `merge_chrome_parts.py`
- `data/raw/brands/*.json.gz` — store snapshots (2026-11-05); `_retired/` is not loaded
- `data/manual/` — `ingredients.csv` (hand-copied lists), `chrome_log.csv` (every page visited + status),
  `discontinued.csv` (removed pages, skipped by the loader), `todo_ingredients.csv` (generated), `parts/`
- `eval/`, `report/`, `ml/`, `models/SOURCES.md`, `docs/` (plans), `scripts/overnight/`

## Rules that must not break

- **Safety filter first.** Restricted families/ingredients, budget and category are hard filters; a product without a
  full list is excluded whenever any restriction is set ("incomplete"). Unmatched label tokens are still scanned by
  `family_of_unmatched`. Never let scoring, ratings or AI suggestions bring back a filtered product.
- **AI suggestions only pre-fill answers** the user confirms. Thresholds come from `report/model_evaluation.json`
  (`SUGGEST_THRESHOLD_SKIN = null` = off, acne 0.89); `ml/evaluate_models.py --check` enforces the match. Photos never
  leave the browser. Never `trust_remote_code`; run Python that reads downloaded files with `python -I`.
- **Honest data and claims.** No invented ratings, reviews, badges or numbers. Report weak results as weak
  (see `report/model_evaluation.md`, `eval/weights_report.md`).
- **Data collection.** Brand stores only, after robots.txt, one page at a time. Never scrape Amazon / Flipkart /
  Nykaa / Myntra / Meesho (their terms forbid it). Never get around a bot check, CAPTCHA or login. `fetch_brands.py`
  refuses cross-domain redirects. Copy ingredient lists exactly as written; when unsure, log `not_found`.
- `data/manual/todo_ingredients.csv`, `data/processed/`, `data/skincare.db` and `report/*` are generated: rebuild,
  don't hand-edit. Hand-copied lists in `data/manual/ingredients.csv` are trusted as full lists (`ingredients_source = manual`).
- **Security headers / CSP** are set in `backend/app/main.py` (`CSP`, `SECURITY_HEADERS`). No inline scripts or
  `on...=` attributes in HTML/JS (a test enforces it); add new external hosts to the CSP deliberately. Inputs are
  size-capped (search 100 chars / 8 words, list fields, 20 KB POST bodies). Links and images go out https-only.
- Server requirements stay light: ML packages only in `requirements-ml.txt`. Line length 100 (ruff E, F, I).

## Git and GitHub (owner's preferences)

- Repo: `harsha-516/ai-skincare-product-analyzer`. Remote uses the SSH alias
  `git@github-hazard:harsha-516/ai-skincare-product-analyzer.git` (key `~/.ssh/id_ed25519_hazard`).
- Commit with the repo's **local** identity (Harsha, GitHub noreply email). Never change it, never use another
  account's identity or credentials.
- **No `Co-Authored-By: Claude` or other Claude attribution lines** in commits or PRs.
- Work on a branch; merge or push to `main` only when asked — pushing `main` redeploys the Render site.

## Status (2026-11-29)

- Catalogue: 500 products, 11 brands; 357 (71%) with full lists, token match 95.06%. Bare Anatomy retired (store moved).
- Tests: 544 (pytest) incl. QA suites `test_qa_*.py` (API, recommender invariants on 400 random profiles, data
  integrity, frontend wiring, HTML/CSS accessibility, photo models) and `test_security.py`.
- Evaluation: 0% rule violations in top 5; P@5 0.632, NDCG@5 0.659 vs best baseline ~0.5; default weights kept.
- Open: human labels for `eval/labels_todo.csv` → `eval/labels.csv`; reviewer columns in
  `report/manual_check_sample.csv`; better photo-model test data with skin-tone labels and real selfies (see
  Limitations in `report/model_evaluation.md`); a manual browser check of the photo step; lists for
  brands that don't publish them online (Pilgrim, mCaffeine) can only come from packs or the brands.

## Working with cheaper models

Repetitive browser work (copying ingredient lists) suits Haiku with `claude --chrome --model haiku` following
`docs/CHROME_INGREDIENTS_PLAN.md`; parallel sessions write only to `data/manual/parts/<slug>_*` and are merged with
`pipeline/merge_chrome_parts.py`. Multi-file code or design work suits Sonnet. Plans for other sessions live in `docs/`.
