# Session log: photo skin-sign models (2026-12-06)

Branch: `feature/photo-concern-models` (from `main` at `37a26fd`). Nothing committed or pushed yet, so
the live Render site is unchanged.

## What you asked for

1. The face scan only judged acne. It should also detect dark circles, pigmentation and similar
   signs, using **pretrained models** (like the acne and face-detection models), not hand-set
   colour and brightness comparisons.
2. Products should be recommended from **both** the questionnaire and the skin analysis.
3. Delete the two `.patch` files from the earlier session.
4. Write this file.

## Outcome in one paragraph

Wrinkles are now detected by a pretrained model (MIT licence) running in the browser. **No working,
usable pretrained model exists publicly for dark circles or pigmentation.** The only one found was
tested and is broken (details below), and the other candidate is AGPL-licensed. So, as you chose,
those signs (plus redness and pores) are tick boxes, and a training script and guide are ready for you
to train a real detector on a free GPU. Everything confirmed in the photo step (the wrinkle-model
finding and anything ticked) now feeds the recommender together with your questionnaire answers.
This was checked end to end in a browser.

## Step by step

### 1. Looked at what was there
* `photo-concerns.patch` had **already been committed to `main`** as `37a26fd` ("Add photo checks for
  other skin concerns..."): the colour-comparison code (`skinConcerns.ts`, CIELAB patches under the
  eyes, cheeks, forehead) was live. `photo-fix-2.patch` was never applied (it no longer applied cleanly).
* The backend already accepted photo findings (`scan` in `/api/recommend`) and weighs them with the
  answers (ticked concern = 1, photo finding adds its strength).
* **Deleted** `photo-concerns.patch` and `photo-fix-2.patch`, and replaced the colour-comparison code.

### 2. Searched Hugging Face for pretrained models
Searched for dark circle, pigmentation, wrinkle, redness, skin problem/condition/analysis models.
Most are skin-disease classifiers (melanoma, eczema…), unlicensed, or empty uploads. Shortlist:

| Model | Covers | Licence | Result |
|---|---|---|---|
| `imfarzanansari/skintelligent-wrinkles` | wrinkle / none | MIT | **Used** (works, see 4) |
| `Doha000/detr-skin-problems` | acne, blackheads, dark spots, pores, eye bags, redness, whiteheads, wrinkles | none stated | **Broken**, removed (see 3) |
| `zikabyte/skin-problem-detection-demo` | mole, acne, rosacea, wrinkle | ONNX says **AGPL-3.0** | Works but weak; left out (your choice) |

### 3. The DETR detector (first choice) turned out broken
* You approved it despite the missing licence. Converted to int8 ONNX (43 MB).
* Your test in the browser showed one box from the face centre to the corner. Investigation: **every
  one of its 100 detections returns the box [1, 1, 1, 1] at about 100% confidence, on every photo**.
  All weights load correctly, and it behaves the same under transformers 5.0 (the version that saved
  it), so the published model itself is broken. Its claimed mAP 0.83 can't be reproduced.
* Removed from the site and the converter; documented in `models/SOURCES.md` and the README.

### 4. The wrinkle model works
* Converted to int8 ONNX (`frontend/public/models/wrinkles/`, 89.3 MB).
* `ml/check_concern_models.py` → `report/concern_models.md`: the int8 file agrees with PyTorch on 19 of 19
  photos (max difference 0.03). On 15 younger adults P(wrinkle) was 0.02 to 0.22; on 4 older adults
  0.24 to 0.94 (3 of 4 found). **Not an accuracy test** (no labelled photos exist for this).
* In the browser, an older face gave "Wrinkles or fine lines: found (95% confidence)".

### 5. The AGPL detector: checked, left out
Its ONNX metadata says AGPL-3.0 (Ultralytics), which doesn't fit this MIT repo. On 15 faces it found
only a few acne-like bumps (scores 0.25 to 0.43). You chose to leave it out.

### 6. Website changes (`frontend/`)
* `src/ai/skinConcerns.ts`: rewritten. Runs the wrinkle model on the face crop; supports an optional
  trained detector (`DETECTOR_MODEL`, currently `null`) that draws coloured boxes on the face.
* `src/ai/skinModel.ts`: shared `loadPipeline()` for any local model (classification or detection).
* `src/ai/imageCheck.ts`: removed the eye/nose/mouth landmark code that only the colour rules used.
* `src/pages/analyze/PhotoStep.tsx`: new "Other skin signs" card: "Checked in your photo" (wrinkles
  with confidence) and "Our photo scan can't check these yet. Tick any you can see in a mirror" (dark
  spots/pigmentation, dark circles/eye bags, redness, enlarged pores). Found signs start ticked;
  "Add to my recommendations" sends them. Boxes on the face appear once a detector is trained.
* `src/styles/app.css`: styles for the card and the box preview.

### 7. Recommendations from questionnaire + photo
* `backend/app/recommender.py`: photo concerns are now `dark_spots, dark_circles, redness, pores,
  ageing, acne` (was `oiliness`, which no model reports). A model finding sends its confidence, a
  sign the user ticked alone sends 0.5; a concern in both the answers and the photo counts most.
* Checked in the browser: dry skin + budget from the questionnaire, wrinkles (model) + dark circles
  (ticked) from the photo → results tagged "Photo: dark circles", "Photo: fine lines", with reasons
  like "For dark circles and puffiness from your photo step: contains Caffeine."

### 8. Training path for dark circles and pigmentation
* `ml/train_skin_signs.py`: fine-tunes `facebook/detr-resnet-50` (Apache-2.0, pinned) on one or more
  Roboflow COCO exports, maps their class names to our six signs, reports AP@0.5 and precision/recall
  per class, and exports int8 ONNX to `frontend/public/models/skin-signs/`. Transformers only, no
  Ultralytics (AGPL). Smoke-tested on CPU (tiny fake dataset: trains, evaluates, exports a 43 MB file).
* `docs/TRAIN_SKIN_SIGNS.md`: step-by-step guide (download data → train on Colab/Kaggle GPU → check
  the report → switch on). Candidate CC BY 4.0 datasets: buyume "Dark_circle" (458 images:
  darkcircle, spots, pigmentation, acne) and "Facial Skin Monitoring" (996 images).
* This laptop (i5-1334U, no NVIDIA GPU) is too slow for real training.

### 9. Other files
* `ml/convert_models.py`: adds the wrinkle model, `--only NAME`, and `export_detector()` /
  `conv_weights_to_int8()` (int8 Conv weights so a DETR file fits under GitHub's 100 MB limit).
* `requirements-ml.txt`: added `timm==1.0.31` and `accelerate==1.16.0`.
* `models/SOURCES.md`, `README.md`, `CLAUDE.md` (status): models used, models rejected and why,
  check photos and their licences.
* Tests: `frontend/tests/concerns.test.ts` (rewritten), `backend/tests/test_scan.py` (new concerns,
  frontend/backend lists match), `backend/tests/test_qa_models.py` (wrinkle files, no detector sneaks
  back, training classes match the site), `frontend/e2e/ai-model.spec.ts` (wrinkle model loads in a
  real browser).
* Local only (git-ignored): `.venv-ml/` (Python 3.12 ML environment), `ml/cache/`, check photos in
  `data/raw/ml_eval/unidata-preview/` (CC BY-NC-ND preview) and `data/raw/ml_eval/commons-older/`
  (Wikimedia Commons).

## Checks run (all passing)
* `ruff check .` clean; `python -m pytest`: 767 passed, 1 skipped.
* Frontend: `npm run lint`, `npm run typecheck`, `npx vitest run` (98 passed), `npm run build`.
* `npm run e2e` against a local server: 36 passed (including both `@slow` model loads).
* Manual browser run of the photo step and results, as described in 7.

**Windows note:** this PC has `git config core.autocrlf=true`, so `frontend/index.html` is checked out
with CRLF line endings. A local build then fails 26 pytest checks that compare the served `index.html`
with the file (line endings only; CI on Linux is unaffected, and it failed the same way before this
session). To test locally, convert that file to LF before `npm run build`.

## Still open
* **Train the dark-circle / pigmentation detector** (`docs/TRAIN_SKIN_SIGNS.md`), then set
  `DETECTOR_MODEL = "skin-signs"`. Until then those signs are user-ticked.
* Download size: the photo step now fetches about 178 MB the first time (acne 89 + wrinkles 89),
  cached by the browser afterwards.
* Review and commit this branch; merge to `main` only when you want to redeploy Render.

## Follow-up (same day): "nothing is being detected now"

You tested two selfies and saw no findings, while the earlier detector "found everything". That
earlier result was not real detection: the broken DETR model reported the same signs, at about 100%,
for every face (redness on 15 of 15 test faces, dark spots and eye bags on 13 of 15), and in your own
screenshot all 35 boxes were one identical rectangle. It cannot come back. Real detection of dark
spots, dark circles, pores and blackheads needs a trained model, and you chose to train one.

Done for that:
* `ml/train_skin_signs_colab.ipynb`: run-in-order notebook for Colab or Kaggle (free T4 GPU). It asks
  for your Roboflow API key in a hidden box, downloads the latest version of each dataset in COCO
  format, reads each dataset's licence and skips anything not openly licensed, shows the label mapping,
  trains (resumable, optional Google Drive checkpoints), prints the test results and gives you
  `skin-signs.zip`. Its code cells are syntax-checked; the Roboflow download and the GPU training
  could not be run here (no key, no GPU).
* `ml/train_skin_signs.py`: added `--dry-run` (labels and mapping only) and `--resume`.
* Datasets: Roboflow's site blocks automated reading (Cloudflare check), so licences were taken from
  search listings and must be confirmed on each page. Best match: merve "skin redness" (Acne,
  Blackheads, Dark-Spots, Englarged-Pores, Eyebags, Oily-Skin, Skin-Redness, Whiteheads; CC BY 4.0
  per the listing), plus buyume "Dark_circle" and "Facial Skin Monitoring".

Running without pushing: `skin-signs-kit.zip` (project root, 14 KB, git-ignored) holds the three files
the notebook needs (training script, converter, ML requirements) plus the notebook. Upload the notebook
and drag the kit into Colab's Files panel; the notebook unpacks it instead of cloning from GitHub.
Tested: the kit unpacks into an empty folder and the script runs from there.

Next steps: run the notebook, unzip `skin-signs.zip` into
the project, then Claude checks the test results and switches the detector on (`DETECTOR_MODEL`).

## Follow-up 2 (same day): back to the earlier version for the presentation

You asked to go back to the version from your first test (the "Skin signs in your photo" card that
lists dark spots, dark circles, redness, pores, wrinkles and acne with "found in N areas", boxes on
the face and "Add to my recommendations"), because the later two-list card was confusing.

Done: restored that version from Claude's saved copies of the files (it had never been committed):
`frontend/src/ai/skinConcerns.ts`, `frontend/src/pages/analyze/PhotoStep.tsx`,
`frontend/tests/concerns.test.ts`, `ml/check_concern_models.py` and the model test in
`backend/tests/test_qa_models.py`. The `Doha000/detr-skin-problems` detector was downloaded again
(same pinned commit) and converted (`python -I ml/convert_models.py --only skin-problems`, 43.2 MB).
The wrinkle model stays. The recommender was not changed: confirmed signs still go to it with the
questionnaire answers. The training script, notebook and kit stay in the repo for later.

Checked: ruff, pytest (766 passed, 1 skipped), lint, typecheck, Vitest (96), build; in the browser a
test face gave the same card as your screenshot, and the results showed "Photo: dark spots / dark
circles / redness / breakouts" with reasons.

**Known problem, unchanged:** this detector reports nearly the same signs at about 100% on every face,
and its boxes are all the same rectangle (see Follow-up 1 and `models/SOURCES.md`). Its findings are
not a real reading of the photo. The real fix is still the trained detector.
