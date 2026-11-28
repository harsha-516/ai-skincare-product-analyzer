# SkinAnalyzer — Improvement Plan

Written 2026-11-27 after a full review of the code, data and evaluation. Hand this file to whoever
implements the work. Each task has a goal, the files to touch, the steps, and the checks that show
it is done. Do the phases in order: later phases depend on the data and tests from earlier ones.

## Context (read first)

- Run everything from the repository root.
- Setup: `pip install -r requirements-dev.txt` (adds pandas, rapidfuzz, pytest, httpx).
- Data flow: `pipeline/fetch_brands.py` (network, slow) → `data/raw/brands/*.json.gz` →
  `pipeline/build_data.py` → `data/skincare.db` + `data/processed/*.csv` + `report/data_audit.md`
  → `backend/app/` (FastAPI, reads the DB) → `frontend/`.
- `eval/run_eval.py` writes `report/evaluation.md` and `report/evaluation.json`.
- Baseline at the time of review: `python -m pytest` → 21 passed.
- **Do not re-run `fetch_brands.py`** unless a task says so. Rebuild offline with `build_data.py`.
- After any pipeline change: run `python pipeline/build_data.py`, then `python -m pytest`, then
  `python eval/run_eval.py`, and commit the regenerated DB, CSVs and reports together with the code.
- Keep the existing code style: typed Python, small functions, plain-English user-facing strings,
  rupee formatting via `_money`.

## Key findings this plan addresses

1. **Safety bug:** the avoid-ingredient filter checks only ingredient tokens that matched the
   reference vocabulary. Unmatched tokens are ignored. Confirmed cases:
   - Dot & Key "Barrier Repair Gentle Hydrating Face Wash" has `fragrance . ifra certified`
     (unmatched) and passes an `avoid_families=["fragrance"]` filter. It is the top result for
     personas P12 and P16.
   - Dr. Sheth's "Moringa & Vitamin C Cleansing Oil" has `rose oil` (unmatched) and passes
     `avoid_families=["essential_oils"]`.
2. The ingredient parser lets marketing text through as ingredients (`"paraben free"`,
   `"sulfate free"`, `"more details"`, `"controls excess oil & unclogs the pores..."`), and does not
   split `(and)` / `&` compound tokens.
3. Only 78 of 586 products (13%) have a full ingredient list, and 143 (24%) have no ingredient
   information. Minimalist, The Derma Co, Foxtale and others have no lists.
   `data/manual/ingredients.csv` exists to fill the gap but is empty.
4. Actives read from descriptions are noisy. Example: a "SPF 50 Lip Balm" gets credited with Kojic
   Acid, Ceramides, Peptides and Hyaluronic Acid from its description text.
5. `rating` is empty for every product, so the tie-breaker in `popularity()` and the "Rated X"
   reason never work. Skin-type tags cover only 27% of products. 99 products have no concern
   evidence at all.
6. Evaluation problems:
   - The relevance labels are loose regexes on brand tags.
   - Two ablations (no C, no B) beat the full model.
   - "Recall@5" uses a non-standard definition.
   - The violation check reuses the same matched-only families, so it cannot catch bug 1.
   - The explanation coverage count includes boilerplate reasons.
   - Persona P16 is labelled "$20".
7. Smaller issues: category rule misfires ("Serum Cream" → Serum, "Massage Oil" → Face oil), no CI,
   and the empty reviewer columns in `report/manual_check_sample.csv`.

---

## Phase 1 — Fix the restriction filter (highest priority)

### T1.1 Write failing tests for unmatched restricted ingredients
- **File:** `backend/tests/test_api.py`
- **Steps:**
  - Add tests asserting that, with `avoid_families=["fragrance"]` and category `Cleanser`, the
    product whose name contains "Barrier Repair Gentle Hydrating Face Wash" is NOT in the results.
  - Add the same check for `avoid_families=["essential_oils"]` and "Moringa & Vitamin C Cleansing
    Oil".
  - Add a generic test: for every product with `has_full_list`, if any raw unmatched token contains
    `fragrance|parfum|perfume`, the product must carry the `fragrance` family.
  - Look products up by name substring, not by ID: IDs can change between rebuilds.
- **Done when:** the new tests fail on the current code.

### T1.2 Classify unmatched tokens into families by keyword
- **Files:** `pipeline/reference.py`, `pipeline/build_data.py` (the families loop that starts after
  `ing_lookup = ...`, around the `fams, evid, strengths = [], [], []` block).
- **Steps:**
  1. Add `family_of_unmatched(token: str) -> list[str]` to `reference.py`. It is a conservative
     keyword classifier on the raw token text:
     - `fragrance|parfum|perfume|aroma` → `fragrance`
     - `\b(rose|lavender|tea tree|eucalyptus|peppermint|lemon|orange|bergamot|...)\s+oil\b`, or
       `essential oil` → `essential_oils`
     - `paraben` → `parabens`. **Do not** count tokens with `paraben[- ]free`: those are claims,
       see T1.3.
     - `(lauryl|laureth) sulph?ate` → `sulfates`
     - the drying alcohols set or `alcohol denat` → `drying_alcohol`
     - any EU allergen name appearing as a substring → `fragrance_allergens`
  2. In `build_data.py`, add `family_of_unmatched(t)` for each of `p["unmatched"]` to the product's
     family set `f`.
  3. Store the unmatched tokens on the product so the backend and eval can see them. Check that
     `pipeline/database.py` keeps them. Today only `unmatched_count` is stored, so add a JSON
     column `unmatched` to the `products` table and load it in
     `backend/app/catalogue.py` → `Product`.
- **Done when:** the T1.1 tests pass after `python pipeline/build_data.py`.

### T1.3 Clean the ingredient parser
- **File:** `pipeline/build_data.py`: `NOISE_PATTERNS`, `clean_token`, `split_top_level`, and the
  token loop around line 210.
- **Steps:**
  1. Drop tokens that are claims or prose: they match `\bfree\b`, `more details`, `certified`, or
     contain 6 or more words with no chemical-looking word. Count dropped tokens in the audit as
     "prose removed".
  2. Split compound tokens on ` (and) ` and ` & ` (for example
     `c14-22 alcohols (and) c12-20 alkyl glucoside`) before matching. Run each part through the
     matcher.
  3. Strip trailing text after `. ` inside a token (`fragrance . ifra certified` → `fragrance`).
- **Done when:**
  - The share of unmatched tokens in `report/data_audit.md` goes down.
  - No token in `data/processed/products.csv` → `unmatched` contains `free` or `more details`.
  - All tests pass.

### T1.4 Make the eval violation check truly independent
- **File:** `eval/run_eval.py` → `violations()` (line 47).
- **Steps:**
  1. Also scan the raw unmatched tokens with `family_of_unmatched`. Better still, re-scan the raw
     `ingredients_text` with simple keyword rules, so the check does not share code paths with the
     filter.
  2. Treat a product as `unverifiable` when `not p.has_full_list`. Today it only checks
     `completeness == "missing"`, which is inconsistent with the filter, which also excludes
     `actives`.
- **Done when:** the eval still reports 0% violations after T1.2/T1.3, and re-introducing the bug
  (temporarily reverting T1.2) makes it report more than 0%.

---

## Phase 2 — Data coverage and accuracy

### T2.1 Fill `data/manual/ingredients.csv`
- **File:** `data/manual/ingredients.csv`. Columns: `url,ingredients,checked_by,checked_on`. `url`
  must exactly match the product URL in `data/processed/products.csv`.
- **Steps:**
  1. List the products to cover with
     `completeness in ('actives','missing')`, sorted by brand. Start with Minimalist (39 products),
     then The Derma Co (119), Foxtale (71) and Pilgrim (68).
  2. Copy each full INCI list from the brand's product page or the pack. Copy it by hand or with
     the user's own browser; do not bypass the stores' bot checks.
  3. Target: at least 150 more products with full lists. Prioritise Serum, Moisturiser, Sunscreen
     and Cleanser.
- **Note:** this is manual data entry. If the implementing model cannot browse, it should produce
  `data/manual/todo_ingredients.csv` (URL, brand, name) for a human to fill, and stop.
- **Done when:** the share of products with an ingredient list in `report/data_audit.md` rises from
  13.3% to at least 40%.

### T2.2 Restrict named actives to the product title
- **File:** `pipeline/build_data.py` → `named_actives()` (line 72) and its call site
  (`named_actives(f"{p['name']} {p['description']}")`).
- **Steps:**
  1. Read actives from the title only.
  2. Also allow the description, but only for sentences that contain "with", "contains",
     "enriched", "powered by" or "formulated with" and do not contain "unlike", "instead of",
     "pair" or "use with".
  3. Keep evidence from the title at strength 1.0, and give description-only evidence at most 0.5.
- **Done when:** the "SPF 50 Lip Balm" products no longer list Kojic Acid, Ceramides or Peptides.
  Spot-check 20 random `actives` products and note the result in `report/data_audit.md`.

### T2.3 Fix category rules
- **File:** `pipeline/sources.py` → `CATEGORY_RULES` (line 47).
- **Steps:**
  1. Put Moisturiser before Serum when the title contains `serum[- ]cream` or `cream`. Simplest
     option: add an explicit rule `serum[- ]?cream` → Moisturiser ahead of the Serum rule.
  2. Exclude `massage oil` and `beauty oil` unless the title also says "face".
  3. Add a unit test in a new file `backend/tests/test_pipeline.py` with about 15 title → category
     cases. Import `category_of` from `pipeline/sources.py` by adding `pipeline/` to `sys.path`.
- **Done when:** the new test passes and `report/data_audit.md` shows the category table.

### T2.4 Ratings: remove or source them
- **Files:** `backend/app/recommender.py` → `popularity()` (line 125), the rating reason in
  `explain()`, `pipeline/database.py` (rating is written as `None`).
- **Decision:** the feeds have no ratings. Unless a ratings source is added, simplify
  `popularity()` to `-featured_rank`. Keep the rating reason behind `if p.rating` (it already is)
  and add a code comment saying ratings are not collected yet.
- **Done when:** tests pass and the README "Known limitations" mentions that there are no ratings.

---

## Phase 3 — Evaluation that means something

### T3.1 Hand-labelled relevance
- **Files:** new `eval/labels.csv` (`persona_id,product_id,relevant` with 0/1/2), and
  `eval/run_eval.py` → `is_relevant()` (line 43).
- **Steps:**
  1. For each of the 20 personas, take the union of the top 10 from: this project, featured,
     cheapest, and one random seed.
  2. Write that pool to `eval/labels_todo.csv` with product name, category, price and key actives,
     so a human can label it.
  3. Change `run_eval.py` to use the graded labels when `eval/labels.csv` exists. Use graded NDCG
     (gain = 2^rel − 1). Fall back to the store tags otherwise, and print which labels were used.
- **Note:** labelling must be done by a person, or at least reviewed by one. The model should only
  build the pool and the code path.

### T3.2 Fix metric definitions and the report
- **File:** `eval/run_eval.py` → `metrics()`.
- **Steps:**
  1. Report standard Recall@5 (hits ÷ all relevant eligible products). Rename the current one to
     "capped recall", or drop it.
  2. Skip personas with fewer than 5 eligible products from the ranking averages (P10, P13 and the
     others the table shows), and list them separately. They make ranking metrics meaningless.
  3. Explanation coverage: count only "substantive" reasons, excluding the price/budget line and
     the discount line.
  4. Add a short "Discussion" section to `report/evaluation.md` that explains the ablation results
     (no C, no B beating the full model) honestly: weak labels, small pools.
- **Done when:** `report/evaluation.md` regenerates with the new sections.

### T3.3 Tune the weights only after T3.1
- If the ablations still beat the full model with the human labels, run a small grid search over
  the weights (step 0.05, sum = 1). Use leave-one-persona-out validation so the result is not
  overfitted to 20 personas.
- Report the chosen weights and change `DEFAULT_WEIGHTS` in `backend/app/recommender.py` only if
  the improvement holds out-of-sample.

### T3.4 Small fixes
- `eval/personas.json` line 278: change "under $20" to "under ₹…". Use the actual `budgetMax` value
  of that persona.
- Fill or delete the reviewer columns in `report/manual_check_sample.csv`. If a human does the
  check, record the error rate in `report/data_audit.md`.

---

## Phase 4 — Engineering hygiene

### T4.1 CI
- Add `.github/workflows/test.yml`. It sets up Python 3.11, runs
  `pip install -r requirements-dev.txt`, `python pipeline/build_data.py`,
  `git diff --exit-code data/skincare.db` (this one is optional and may be noisy, so skip it if
  binary diffs are flaky), and `python -m pytest`.
- Add `ruff` to `requirements-dev.txt` with a minimal `ruff.toml`, and run `ruff check` in CI. Fix
  or ignore the existing findings in a single commit.

### T4.2 More tests
- `backend/tests/test_pipeline.py`: `split_top_level` (keeps commas in `1,2-hexanediol`),
  `clean_token`, the `Matcher` exact/variant/fuzzy cases, `family_of_unmatched`, `category_of`.
- Fuzzy-match audit: print every `fuzzy` match (token → key) to `report/fuzzy_matches.csv` during
  the build. Have a human check it. Raise `FUZZY_CUTOFF` if wrong chemicals show up.

### T4.3 Update the README
- Update the counts, the limitations (ratings, ingredient coverage, labels) and the evaluation
  summary after Phases 1–3.

---

## Task checklist

Status as of 2026-11-27 (branch `improve/filter-data-eval`): 161 tests pass, `ruff check .` clean.

- [x] T1.1 Failing tests for unmatched restricted ingredients
- [x] T1.2 Keyword family classifier for unmatched tokens and store the unmatched tokens in the DB
- [x] T1.3 Parser cleanup (prose tokens, `(and)` / `&` splitting, trailing text)
- [x] T1.4 Independent violation check in the eval
- [ ] T2.1 Manual ingredient lists — **HUMAN**: `data/manual/todo_ingredients.csv` (503 rows) is ready;
      fill `data/manual/ingredients.csv` (see `data/manual/README.md`)
- [x] T2.2 Named actives from the title, stricter description parsing
- [x] T2.3 Category rule fixes and tests (+ bundle exclusion)
- [x] T2.4 Ratings removed from ranking logic
- [ ] T3.1 Hand-labelled relevance — code path and pool done; **HUMAN**: label
      `eval/labels_todo.csv` (0/1/2) and save as `eval/labels.csv`
- [x] T3.2 Metric fixes and discussion section
- [~] T3.3 Weight tuning script done (`eval/tune_weights.py`); store-tag labels show no significant
      gain, defaults kept. Rerun after T3.1.
- [~] T3.4 P16 label fixed; manual-check sample reviewer columns still empty (**HUMAN**)
- [x] T4.1 GitHub Actions CI and ruff (workflow not yet run on GitHub)
- [~] T4.2 Pipeline unit tests and fuzzy-match audit done; **HUMAN** second look at
      `report/fuzzy_matches.csv` (`amp/hema crosspolymer`)
- [x] T4.3 README refresh

Known gaps left: gift minis / "Mystery Duo" items can pass the scope filter; "AHA/BHA" in titles
is not a named active; Face oil has 2 products, so persona P19 has no eligible products.

## Rules for the implementer

- Work on a branch, not `main`. Commit after each task with a clear message.
- After each task: `python pipeline/build_data.py` (if the pipeline changed), `python -m pytest`,
  `python eval/run_eval.py`. All must succeed before moving on.
- Never weaken a test to make it pass. Never bypass the brand stores' bot protection.
- Tasks needing human judgement (T2.1 data entry, T3.1 labelling, T4.2 fuzzy audit) should produce
  a TODO file and stop, not invent data.
