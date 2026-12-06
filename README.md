# SkinAnalyzer: AI Skincare Product Analyzer

An ingredient-aware skincare recommender for India. You give it your skin type, sensitivity,
concerns, budget in rupees, the product type you want and the ingredients you avoid. Products
that break any of your rules are removed **before** scoring. The rest are ranked with a weighted
compatibility score, and every recommendation explains in plain language why it was chosen, with
a link to the exact product on the brand's official store and buttons to compare it on Amazon,
Flipkart, Nykaa, Myntra, Meesho and Purplle.

> Informational guidance only. It is not a medical diagnosis and does not promise that a product will suit you.

**Products:** 500 real face-care products from 11 Indian brands' official online stores
(Minimalist, The Derma Co, Dr. Sheth's, Dot & Key, Pilgrim, Plum, Foxtale, Re'equil, Deconstruct,
mCaffeine and Hyphen), with INR prices, MRP, sizes, photos and product links. 357 of them (71%)
have their full ingredient list. See
[`report/data_audit.md`](report/data_audit.md) for the current counts and
[`data/SOURCES.md`](data/SOURCES.md) for how the data is collected.

## Architecture

```
 Browser (frontend/, React app)         Backend (backend/app/)                      Database
 ──────────────────────────────         ──────────────────────                      ────────
 / · /analyze · /products       HTTP    FastAPI  /api/meta                         data/skincare.db
 /products/:id · /ingredients ─────────►         /api/products  /api/products/{id}  (SQLite, read-only)
 /ingredients/:key              JSON             /api/ingredients /api/ingredients/{key}
                                                 /api/recommend   (POST)        ◄── built by
 ai/imageCheck.ts: face detection and              │                                 pipeline/build_data.py
 photo quality check, in the browser only          └─ recommender.py: hard filters → weighted score → reasons
 ai/skinModel.ts: acne / skin-type suggestions
 (open-source ViT models, int8 ONNX,
 transformers.js, in the browser only)
```

* **Database:** `data/skincare.db` is a SQLite database. Tables: `products`, `ingredients`, `product_ingredients`
  (label order), `product_families`, `product_concerns`, `ingredient_families`, `ingredient_concerns`, plus a full-text
  search index `products_fts`. The schema is in [`pipeline/database.py`](pipeline/database.py). The pipeline is the
  only writer; the backend opens the database read-only.
* **Backend:** FastAPI, in [`backend/app/`](backend/app). `catalogue.py` loads the database once at startup.
  `recommender.py` validates the profile, applies the hard filters, scores and explains. `main.py` defines the routes and
  serves the frontend. Interactive API docs are at `/api/docs`.
* **Frontend:** a single-page app in [`frontend/`](frontend): React 18, TypeScript (strict), Vite and React Router,
  with TanStack Query for API data. `npm run build` writes `frontend/dist/`, which FastAPI serves (unknown
  non-API paths fall back to `index.html`, so `/products/abc` works on refresh). Everything is self-hosted: fonts,
  transformers.js, MediaPipe and the ONNX Runtime wasm files are bundled or copied into the build, with no CDN.
  A selfie is checked on the user's own device (MediaPipe face detection plus focus, light and resolution checks)
  and is never uploaded.

### The score (Module 4)

`S = 0.35·C + 0.25·I + 0.20·K + 0.20·B`, applied only to products that pass every hard rule.

* **C, concern match:** for each chosen concern, the strongest matching ingredient. 1.0 for a targeted active
  (for example niacinamide or salicylic acid), 0.5 for a supporting ingredient (for example glycerin or aloe).
  Uses the full ingredient list when the brand publishes one, otherwise the actives named on the product.
* **I, preferred ingredients:** the share of the user's preferred ingredients that the product contains.
* **K, skin-type fit:** the brand's own skin-type tag on its store. 1 if it matches, 0.2 if not, 0.5 if there is no tag.
* **B, budget fit:** `1 − 0.6 × (price − min) / (max − min)`.
* A component the user left blank is dropped, and the other weights are renormalised.

## Run it

Requires Python 3.10+ and Node 20+ (22 recommended).

```bash
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..   # builds frontend/dist, which the server serves
uvicorn backend.app.main:app --reload
```

Open http://localhost:8000. The API docs are at http://localhost:8000/api/docs. Without `frontend/dist` the
site answers `503 Frontend not built`; the API still works.

**Frontend development** (hot reload; Vite proxies `/api` to port 8000, so keep uvicorn running):

```bash
uvicorn backend.app.main:app --reload      # terminal 1
cd frontend && npm ci && npm run dev       # terminal 2: http://localhost:5173
```

Frontend checks (from `frontend/`): `npm run lint`, `npm run typecheck`, `npx vitest run` (unit and component
tests), `npm run build`, and `npm run e2e` (Playwright against a running server; install the browser once with
`npx playwright install chromium`, then start `uvicorn backend.app.main:app --port 8020` or set `E2E_BASE_URL`).
The `@slow` e2e test downloads and runs the acne model in a real browser.

### Refresh prices, rebuild the data, evaluation and tests

```bash
pip install -r requirements-dev.txt
python pipeline/fetch_brands.py # brand stores → data/raw/brands/ (polite, takes a while; see note)
python pipeline/merge_chrome_parts.py  # per-brand ingredient lists in data/manual/parts/ → data/manual/
python pipeline/build_data.py   # raw data → data/skincare.db, data/processed/*.csv, report/data_audit.md
python eval/run_eval.py         # 20 personas → report/evaluation.md, report/evaluation.json
python eval/tune_weights.py     # leave-one-persona-out weight search → eval/weights_report.md
python -m pytest                # API, recommender, pipeline, evaluation and built-site tests (page tests need frontend/dist)
ruff check .                    # lint (also run in CI: .github/workflows/test.yml)
```

`requirements.txt` holds only what the website server needs. `requirements-dev.txt` adds the
data pipeline and test tools. `requirements-ml.txt` is only for converting and evaluating the
photo models (see AI photo analysis).

**Note on refreshing:** since late November 2026 the brand stores answer automated feed requests
with a bot check, so `fetch_brands.py` gets no feed and leaves the saved snapshots (fetched
2026-11-05) untouched. It never tries to get around the check, and it refuses to save a feed
that redirects to another domain.

## Deploying (Render, free plan)

The repository includes [`render.yaml`](render.yaml), so Render can set everything up.

1. Sign in at https://render.com with your GitHub account.
2. Click **New +**, then **Blueprint**, and pick this repository.
3. Click **Apply**. Render installs `requirements.txt` and starts
   `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`. The build step also runs
   `npm ci && npm run build` in `frontend/` (Node 20).
4. When the deploy shows **Live**, the site is at `https://skinanalyzer.onrender.com` (or a similar
   name Render assigns). Every push to `main` redeploys automatically.

On the free plan the server sleeps after about 15 minutes without visitors; the first visit after
that takes up to a minute to wake it. To host the frontend on a different domain from the API, set
`ALLOWED_ORIGINS` (comma-separated) on the backend.

## Data (all real and public)

| Data | Used for | Source |
|---|---|---|
| Brands' official Indian stores | Products, ₹ prices, MRP, sizes, photos, product links, skin-type and concern tags, published ingredient lists | Public Shopify catalogue feeds, collected politely after checking robots.txt (`pipeline/fetch_brands.py`) |
| Brands' product pages | 286 full ingredient lists the feeds leave out | Copied page by page in a browser (Claude in Chrome), after checking robots.txt, one page at a time; every page visited is logged with its result in `data/manual/chrome_log.csv` (plan: [`docs/CHROME_INGREDIENTS_PLAN.md`](docs/CHROME_INGREDIENTS_PLAN.md)). Pages found removed are listed in `data/manual/discontinued.csv` and left out. |
| EU CosIng ingredient inventory | INCI names, functions, Annex restrictions | European Commission; reuse permitted under Decision 2011/833/EU. [Mirror](https://huggingface.co/datasets/nad949/CosIng) |
| Indian Skincare Ingredient Flags (CureSkin, 2026) | Pore-clogging ratings, fungal-acne triggers, fragrance allergens, alcohol type, pregnancy caution | [CC BY 4.0](https://huggingface.co/datasets/cureskin/indian-skincare-ingredient-flags) |

**Marketplace prices.** Amazon, Flipkart, Myntra, Meesho and Nykaa don't permit automated
collection of their prices, so the site links to a search for each product on those stores instead.
Real cross-store price comparison needs their official partner APIs (Amazon Product Advertising
API, Flipkart Affiliate API), which need an approved affiliate account.

## AI photo analysis

Step 5 of the skin analysis can look at a face photo and **suggest** a skin type and whether you
have breakouts. It runs entirely in your browser; the photo is never uploaded.
Suggestions never change the ingredient safety filter or the ranking, only pre-fill answers you
can change.

| Job | Model | Licence | Size (int8 ONNX) |
|---|---|---|---|
| Skin type (dry / normal / oily) | [`dima806/skin_types_image_detection`](https://huggingface.co/dima806/skin_types_image_detection) (ViT-base) | Apache-2.0 | 89.3 MB |
| Acne level | [`imfarzanansari/skintelligent-acne`](https://huggingface.co/imfarzanansari/skintelligent-acne) (ViT-base) | MIT | 89.3 MB |

Face finding uses MediaPipe (Apache-2.0); inference uses transformers.js 3.8.1. Both are installed from npm,
bundled into the build and loaded lazily on step 5 from our own origin (`/assets/`, `/mediapipe/`, `/ort/`), with only
our own model files (`frontend/public/models/`, served at `/models/`). No CDN is used, and the CSP has no third-party
script hosts. Exact Hub commits and datasets:
[`models/SOURCES.md`](models/SOURCES.md).

**Accuracy** (full numbers in [`report/model_evaluation.md`](report/model_evaluation.md)):
* int8 conversion keeps the original model's top answer on 98.6% (acne) and 94.4% (skin type, just under the 95% target) of 500 images
  ([`report/model_conversion.md`](report/model_conversion.md)).
* **Skin type:** 51.3% accuracy on 1,945 open face photos (always guessing the biggest class: 35.9%), macro-F1 0.50, almost never confident. No confidence level reached 75%, so its suggestions are switched off (`SUGGEST_THRESHOLD_SKIN = null`) and the model is not downloaded by the site.
* **Acne:** 66.9% accuracy on 2,813 open face photos (acne vs. not), no better than always saying no acne (69.1%). Only confident acne calls are shown (`SUGGEST_THRESHOLD_ACNE = 0.89`): 82.5% correct on those 515 photos.
* Test data are two user-uploaded Kaggle sets of unknown origin, so real selfies may differ.
* Accuracy per skin tone is unknown. Not a medical device.

**Rerun** (needs Python 3.12 and `pip install -r requirements-ml.txt --extra-index-url https://download.pytorch.org/whl/cpu`;
these packages are not needed by the website or CI):
```
python -I ml/convert_models.py                     # download, export, int8-quantise into frontend/public/models/
python -I ml/convert_models.py --parity <images>   # PyTorch vs ONNX agreement
python -I ml/evaluate_models.py                    # writes report/model_evaluation.{md,json}
python -I ml/evaluate_models.py --check            # thresholds in frontend/src/ai/skinModel.ts match the report
```

### Other visible signs (wrinkles by model; dark circles, pigmentation, redness, pores by ticking)

The photo step's second card (`frontend/src/ai/skinConcerns.ts`) runs one more pretrained model on the face crop,
in the browser: [`imfarzanansari/skintelligent-wrinkles`](https://huggingface.co/imfarzanansari/skintelligent-wrinkles)
(ViT-base, MIT, wrinkle / non-wrinkle, 89.3 MB int8). A wrinkle finding at P >= 0.5 (`WRINKLE_MIN`, hand-set) starts
ticked. Not evaluated against labels (no openly licensed labelled set): on 15 younger adults it gave 0.02 to 0.22, on 4
older adults 0.24 to 0.94, and the int8 file agrees with PyTorch on 19 of 19 photos
([`report/concern_models.md`](report/concern_models.md)).

**Dark circles, dark spots / pigmentation, redness and enlarged pores are not checked by a model**, because no usable
public one exists (2026-12-06):
* `Doha000/detr-skin-problems` (the only detector covering dark spots and eye bags) has no licence and is broken: it
  returns the box [1, 1, 1, 1] at about 100% confidence for every query on every photo, also under transformers 5.0,
  the version that saved it. It was tried and removed.
* `zikabyte/skin-problem-detection-demo` (moles, acne, rosacea, wrinkles) is an Ultralytics YOLO model whose ONNX
  metadata says AGPL-3.0, and on 15 test faces it only found a few acne-like bumps. Not used.

The card lists those signs as tick boxes ("tick any you can see in a mirror"). To check them with a model, train one
on openly licensed data: [`docs/TRAIN_SKIN_SIGNS.md`](docs/TRAIN_SKIN_SIGNS.md) and `ml/train_skin_signs.py` (DETR,
Apache-2.0 tools only, GPU recommended). Setting `DETECTOR_MODEL` then turns on boxes drawn on the face.

Signs the user confirms are sent to `/api/recommend` as `scan` (concern and strength 0-1; the photo is not sent): a
model finding sends its confidence, a sign the user ticked alone sends 0.5. In the concern score a concern ticked in
step 2 weighs 1 and a photo finding adds its strength, so a concern seen in both counts most. Findings only rank
products; they never override the filters.

## Repository layout

```
backend/app/        FastAPI app: catalogue.py, recommender.py, main.py
backend/tests/      API and recommender tests (pytest)
frontend/           React + TypeScript + Vite app: src/ (pages, components, ai/, api/, styles/app.css), public/models
                    (int8 ONNX photo models), tests/ (Vitest), e2e/ (Playwright), dist/ (build output, not committed)
ml/                 convert_models.py and evaluate_models.py (need requirements-ml.txt)
models/SOURCES.md   model commits, licences and datasets
pipeline/           fetch_brands.py (collect), sources.py (brand data), build_data.py (clean, match, tag),
                    reference.py (synonyms, actives, families), database.py (schema),
                    merge_chrome_parts.py (merge per-brand ingredient collection files)
data/raw/           brand-store snapshots (brands/, retired ones in brands/_retired/) and the two
                    ingredient references
data/manual/        ingredient lists copied from product pages, the visit log, discontinued pages,
                    products still without a list (todo_ingredients.csv), per-brand files (parts/)
data/processed/     clean product and ingredient tables (CSV)
data/skincare.db    SQLite database used by the backend
eval/               20 test personas, evaluation, weight tuning, label pool for human labelling
report/             mid-term report (PDF), data audit, evaluation results, model conversion and
                    evaluation, 50-product manual-check sample, fuzzy-match list
docs/               improvement plan, ingredient-collection plan, AI model plan, lint baseline
scripts/overnight/  scripts that restart the collection / model sessions after a usage-limit reset
.github/workflows/  CI: frontend lint, typecheck, Vitest and build, then pytest, ruff and Playwright e2e
```

## Security

* CSP and security headers are set in `backend/app/main.py`: `script-src 'self' 'wasm-unsafe-eval'`, `font-src 'self'`,
  images from our own origin and `https://cdn.shopify.com` only, `connect-src 'self'`. There are no inline scripts and no
  third-party script, font or model hosts. React code never uses `dangerouslySetInnerHTML` (a test and an ESLint rule
  enforce this); external links and images must be https.
* Inputs are size-capped (search 100 chars, list fields, 20 KB POST bodies).
* `npm audit --omit=dev` reports a `sharp` advisory through `@huggingface/transformers` 3.8.1. `sharp` is only used by
  transformers.js on Node (image decoding on a server); it is not part of the browser bundle, so the dependency stays
  pinned at 3.8.1. The remaining audit findings are dev-only tools (the test runner) and are not shipped.
* `react-router-dom` is pinned to 7.18.7 (the 6.30.x line had moderate advisories).

## Project documents

* [`report/PRJ1-mid-term-report.pdf`](report/PRJ1-mid-term-report.pdf): literature review, research gap, objectives, methodology
* [`report/data_audit.md`](report/data_audit.md): product table and ingredient matching (objectives O2 and O3)
* [`report/evaluation.md`](report/evaluation.md): rule violations, Precision/Recall/NDCG@5, baselines, ablations, weight sensitivity (O4–O6)
* [`eval/weights_report.md`](eval/weights_report.md): leave-one-persona-out weight tuning
* [`report/model_evaluation.md`](report/model_evaluation.md) and [`report/model_conversion.md`](report/model_conversion.md): photo models
* [`docs/IMPROVEMENT_PLAN.md`](docs/IMPROVEMENT_PLAN.md): task list and status of the improvement work

**Known limitations.**
* **Ingredient lists:** 357 of the 500 products (71%) have a full ingredient list; 103 have only the actives they
  name and 40 have no ingredient information. Most of the gap is brands that do not publish the list online at all
  (Pilgrim 65, mCaffeine 35, most of the remaining Dr. Sheth's and Foxtale pages), so it cannot be collected from their
  sites. Those products are matched to concerns through the actives named in the product title (full strength) or in
  "contains / with" sentences of the description (half strength), and are left out whenever you set an ingredient
  restriction, because the restriction cannot be checked. `data/manual/todo_ingredients.csv` lists them; a person can
  type lists from the pack into `data/manual/ingredients.csv` (see `data/manual/README.md`).
* **Bare Anatomy** was dropped: its product pages now redirect to its parent company's store (innovist.com). 50
  products from other brands were dropped because their pages were removed.
* **Restrictions** are checked against matched ingredients and also against the raw label tokens the matcher could not
  recognise (for example `fragrance` or `rose oil`), so an unrecognised token cannot hide a restricted ingredient.
* **Prices** are a snapshot from each brand's store on the fetch date (2026-11-05); the stores now block automated
  refreshes. There are no ratings or reviews: the store feeds don't include them, so ties are broken by each store's
  own featured order.
* **Evaluation labels** are still the brands' own store tags (weak labels). `eval/labels_todo.csv` is ready for a person
  to label (0/1/2); save it as `eval/labels.csv` and rerun `python eval/run_eval.py` and `python eval/tune_weights.py`.
  One of the 20 personas (P19, face oil: only 2 face oils in the catalogue) has fewer than 5 eligible products and is
  reported separately. The ablation differences are not statistically significant, and weight tuning did not
  generalise, so the default weights are unchanged.
* **Photo suggestions** come from open-source models we did not train, tested on two small Kaggle face-photo sets of
  unknown origin. Skin type is barely better than guessing, so it is off; only confident acne calls are shown. The
  wrinkle model has no accuracy figure, and dark circles, pigmentation, redness and pores have no working model, so
  the user ticks them. Accuracy across skin tones is unknown (see AI photo analysis).

## Licence

Code: MIT (see `LICENSE`). Datasets keep their original licences, listed above.
