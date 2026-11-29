# Plan: add the AI photo analysis (open-source models, runs in the browser)

For: a coding model (Claude Sonnet) working in this repo with Claude Code.
Goal: when the user uploads a face photo in step 5 of the skin analysis, estimate **skin type**
and **acne level** with two open-source models, show them as suggestions with a confidence, and
let the user apply them to their answers. The photo never leaves the browser.

Do not train a model from scratch. Do not change the recommender's scoring or safety filter.

---

## 0. Ground rules

- Work on a new branch: `feature/ai-photo-analysis` (branch from `main`).
- Commit as the repo's local git identity (already set to Harsha). Do not change git config.
  Do not add "Co-Authored-By" lines. Do not push or merge unless the user asks.
- Downloaded models and datasets are untrusted data: put each in its own folder, run Python that
  reads them with `python -I`, and never execute code shipped inside a model repo
  (`trust_remote_code` must stay `False`).
- Keep the website server light: ML packages (torch, transformers, optimum) go in a new
  `requirements-ml.txt`, **not** in `requirements.txt` or `requirements-dev.txt`. CI must not
  need them.
- Run `python -m pytest` and `ruff check .` before every commit. Both must pass.
- If something in this plan turns out to be impossible (a model will not convert, a file is
  too big), stop and tell the user with the exact error. Do not silently swap in another model.

---

## 1. Models to use

| Job | Model | Licence | Labels | Known quality |
|---|---|---|---|---|
| Skin type | `dima806/skin_types_image_detection` (ViT-base, from `google/vit-base-patch16-224-in21k`) | Apache-2.0 | dry, normal, oily | 65% accuracy, macro-F1 0.65 on 1,529 images (model card) |
| Acne level | `imfarzanansari/skintelligent-acne` (ViT-base) | MIT | Level -1 Clear … Level 4 Very severe (6 classes) | No metrics published — we measure them |
| Face box | MediaPipe Face Detector (already used in `frontend/src/ai/imageCheck.ts`) | Apache-2.0 | face box | already in the project |
| Browser runtime | `@huggingface/transformers` (transformers.js v3) installed from npm (exact pinned version) and bundled, no CDN | Apache-2.0 | — | — |
| Conversion | `optimum[onnxruntime]` (Hugging Face Optimum) | Apache-2.0 | — | — |

Neither model has an ONNX version on the Hub, so we convert them ourselves (task 2).

Record the exact Hub commit hash of each model you download in `models/SOURCES.md` together with
the licence, the model card URL and the date.

---

## 2. Convert the models to ONNX (int8)

Files:
- `requirements-ml.txt`: `torch` (CPU), `transformers`, `optimum[onnxruntime]`, `onnxruntime`,
  `pillow`, `numpy`, `scikit-learn`, `pandas`. Pin exact versions that install on Python 3.12.
- `ml/convert_models.py`.

Steps in `ml/convert_models.py`:
1. Download both models with `huggingface_hub.snapshot_download(repo_id, revision=<hash>)`
   into `ml/cache/<name>/` (git-ignored).
2. Export each to ONNX with Optimum (`ORTModelForImageClassification.from_pretrained(..., export=True)`
   or `optimum-cli export onnx --task image-classification`).
3. Quantise to int8 (dynamic quantisation, `onnxruntime.quantization.quantize_dynamic`, or
   Optimum's `ORTQuantizer` with `AutoQuantizationConfig.avx2(is_static=False)`).
4. Write each model in the **transformers.js layout**:
   ```
   frontend/public/models/skin-type/config.json
   frontend/public/models/skin-type/preprocessor_config.json
   frontend/public/models/skin-type/onnx/model_quantized.onnx
   frontend/public/models/acne/config.json
   frontend/public/models/acne/preprocessor_config.json
   frontend/public/models/acne/onnx/model_quantized.onnx
   ```
   `config.json` must keep `id2label` from the original model.
5. Check: each `model_quantized.onnx` must be **under 95 MB** (GitHub rejects files over 100 MB).
   If not, stop and tell the user (fallback: host the files on the user's own Hugging Face repo).
6. Parity check: run the original PyTorch model and the int8 ONNX model on the same 50+ images
   (from the evaluation data in task 3, or any test faces). Top-1 label must agree on at least
   95% of images; print the agreement and the mean absolute difference in probabilities.
   Save the result to `report/model_conversion.md`.

Add `ml/cache/` and `data/raw/ml_eval/` to `.gitignore`. Commit the `frontend/public/models/` files.

---

## 3. Evaluate the models (this is what makes it honest)

Files: `ml/evaluate_models.py`, output `report/model_evaluation.md` and `report/model_evaluation.json`.

### 3.1 Find evaluation data

Look for openly licensed face photo datasets with labels that match our outputs, **not** the
data the models were trained on:
- the open selfie dataset published in *Scientific Reports* (2026): 3,203 selfies, eight cosmetic
  features (including redness, pores, wrinkles), CC BY 4.0, baselines with the AUCMEDI framework;
- any CC-licensed skin-type (oily/dry/normal) or acne-severity dataset on Kaggle, Roboflow
  Universe or Zenodo that states its licence.

Write what you find (name, URL, licence, size, labels) to `models/SOURCES.md`. If a download
needs a login, give the user exact download steps and the target folder
(`data/raw/ml_eval/<dataset>/`) and wait. Do not use datasets without a stated licence.

### 3.2 Metrics

For each model and each dataset with matching labels:
- accuracy, macro-F1, per-class precision/recall, confusion matrix;
- majority-class baseline (always predict the most common label) for comparison;
- calibration: accuracy per confidence bucket (0.4–0.5, 0.5–0.6, … 0.9–1.0) and expected
  calibration error;
- **threshold choice**: the lowest confidence at which accuracy is at least 75% and coverage
  (share of photos above the threshold) — this becomes `SUGGEST_THRESHOLD` in task 4;
- if the dataset has skin-tone (Fitzpatrick / Monk) labels, the same metrics per tone group.

If a dataset only has related labels (for example acne lesion counts or a 0–10 score instead of
the model's classes), report Spearman correlation between the model's expected level and the
label instead of accuracy, and say so.

Run on the int8 ONNX models (what the website uses), with `onnxruntime` in Python, using the
same preprocessing as `preprocessor_config.json` (resize, normalise).

`report/model_evaluation.md` must state plainly: datasets used, numbers, the chosen thresholds,
and limitations (small datasets, few darker skin tones, not a medical device).

---

## 4. Use the models in the website

### 4.1 `frontend/src/ai/skinModel.ts` (new)

- Import transformers.js from the npm package (exact version in `frontend/package.json`), lazily on step 5.
- Set `env.allowRemoteModels = false`, `env.allowLocalModels = true`, `env.localModelPath = "/models/"`
  so it only loads our own files.
- Lazily create two `pipeline("image-classification", "<skin-type|acne>", { dtype: "q8" })`
  instances (load on first use, cache the promise, show "Loading the AI model (about X MB, first
  time only)…").
- `export async function analyseSkin(faceCanvas)` returns
  `{ skinType: {label, score, all}, acne: {label, level, score, all} }` or throws.
- Export constants `SUGGEST_THRESHOLD_SKIN`, `SUGGEST_THRESHOLD_ACNE` with the values from task 3.

### 4.2 Face crop — `frontend/src/ai/imageCheck.ts`

`checkPhoto` currently draws the face box onto the same canvas it returns. Change it so it
also returns the face box and an **unmarked** crop: `faceCanvas` = the face box from the
original image, enlarged by about 15% on each side, clamped to the image. Only when exactly one
face is found and the photo is usable; otherwise `faceCanvas` is `null`. Keep the existing
return fields so nothing else breaks.

### 4.3 Analysis step — `frontend/src/pages/Analyze.tsx` and `frontend/src/pages/analyze/PhotoStep.tsx`

After a usable photo with a `faceCanvas`:
1. Run `analyseSkin`.
2. Show an "AI suggestion" card under the photo checks:
   - Skin type: "Looks oily (72% sure)". Map labels: dry→`dry`, normal→`normal`, oily→`oily`
     (the model has no "combination").
   - Acne: "Mild acne (64% sure)". Suggest the `acne` concern ("Breakouts") when the predicted
     level is Level 1 or higher.
   - Show only suggestions whose score is at or above the threshold. Below it: "Not sure from
     this photo — your answers are used."
   - Button **"Use these suggestions"**: sets the skin-type radio and ticks the Breakouts concern
     (respect the four-concern limit; if four are already ticked, do not add, and say so). Then a
     toast: "Updated steps 1 and 2 — you can change them." Never change sensitivity, budget,
     category or ingredient choices.
3. Replace the notice "Skin estimates from photos are still in development…" with: "AI
   suggestions come from open-source models and are often wrong. They never override your
   answers and never affect the ingredient safety filter. Your photo stays on this device."
   Add a "How accurate is this?" link to a short section on the site (or the README) with the
   numbers from `report/model_evaluation.md`.
4. If the model fails to load (offline, old browser), show "The AI model could not load, so your
   answers are used" and continue. The analysis must work exactly as before without a photo.

Do not send the photo, the crop or the model output to the server.

### 4.4 Results page

If suggestions were applied, show one line in the results: "Skin type and breakouts were
suggested from your photo (AI) and confirmed by you."

---

## 5. Tests and checks

- `backend/tests/test_models.py` (no torch needed):
  - both `frontend/public/models/*/config.json` exist and `id2label` equals the expected labels;
  - both `onnx/model_quantized.onnx` exist and are under 95 MB;
  - the `/models/...` files are served by the FastAPI static mount (use the existing test client).
- `ml/evaluate_models.py --check` mode that only checks the report files are present and the
  thresholds in `skinModel.ts` match `report/model_evaluation.json`; add it as a pytest test.
- Manual check in Chrome (`claude --chrome`): run `uvicorn backend.app.main:app`, open
  `http://localhost:8000/analyze`, go to step 5, upload 3 test face photos from the
  evaluation data (never a real person's private photo), confirm suggestions appear, apply
  them, and check steps 1–2 changed. Also test: no face, two faces, dark photo, model files
  missing. Take screenshots for the user.

---

## 6. Documentation

- `README.md`: new section "AI photo analysis": what the models are, licences, sizes, accuracy
  from the evaluation, how to rerun `ml/convert_models.py` and `ml/evaluate_models.py`, and the
  limitations. Update "Known limitations" (remove "CNN not trained yet").
- `models/SOURCES.md`: models (repo, commit hash, licence), datasets (URL, licence), dates.
- Update the comment at the top of `imageCheck.ts`.

---

## 7. Order of work and commits

1. `requirements-ml.txt`, `.gitignore`, `ml/convert_models.py`, converted models, parity report → commit.
2. Evaluation data + `ml/evaluate_models.py` + reports + thresholds → commit.
3. `skinModel.ts`, `imageCheck.ts` crop, analysis UI → commit.
4. Tests, README, SOURCES → commit.
5. Manual browser check, screenshots, final summary to the user.

At the end tell the user: model sizes, parity result, evaluation numbers and thresholds, what
changed in the UI, any problems, and what is left.
