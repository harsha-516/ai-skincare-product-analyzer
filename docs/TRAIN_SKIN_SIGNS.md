# Training a skin-sign detector (dark circles, pigmentation, redness, pores, wrinkles, acne)

Why: no public pretrained model that works covers dark circles or pigmentation. The only one found
(`Doha000/detr-skin-problems`) returns the same box for every photo, and the other candidate
(`zikabyte/skin-problem-detection-demo`) is AGPL-3.0 (Ultralytics). So the photo step currently
checks wrinkles with a model and asks the user to tick the other signs. This guide trains our own
detector with Apache-2.0 tools only (transformers DETR), so the result can ship under the repo's MIT
licence as long as the training data allows it.

**Easiest way:** open [`ml/train_skin_signs_colab.ipynb`](../ml/train_skin_signs_colab.ipynb) in Google Colab
(File → Upload notebook, or open it from GitHub) or Kaggle and run the cells in order. It downloads the
datasets with your Roboflow API key, skips any that are not openly licensed, checks the label mapping,
trains, and gives you `skin-signs.zip` to unzip into the project. The code comes from
`skin-signs-kit.zip` (project root, git-ignored), which you drag into Colab's Files panel, so nothing
has to be pushed; without it the notebook clones the `feature/photo-concern-models` branch from
GitHub. Rebuild the kit after changing `ml/train_skin_signs.py`, `ml/convert_models.py` or
`requirements-ml.txt`:

```
python -c "import zipfile; z = zipfile.ZipFile('skin-signs-kit.zip', 'w', zipfile.ZIP_DEFLATED); [z.write(f) for f in ['ml/train_skin_signs.py', 'ml/convert_models.py', 'requirements-ml.txt', 'ml/train_skin_signs_colab.ipynb']]"
```

The steps below are the same thing by hand.

## 1. Get the data (you, in a browser)

Roboflow Universe needs a free account to download. Use **COCO** export format, one folder per dataset.
Check each dataset's licence page before downloading; only use CC BY 4.0 (or more permissive), and
note the name, licence and URL. Candidates found on 2026-12-06 (licences as listed by Roboflow, to be
re-checked):

| Dataset | Labels | Images | Licence shown |
|---|---|---|---|
| [merve / skin redness](https://universe.roboflow.com/merve-dgwfl/skin-redness-rykxo) | Acne, Blackheads, Dark-Spots, Englarged-Pores, Eyebags, Oily-Skin, Skin-Redness, Whiteheads | not seen | CC BY 4.0 (search listing) |
| [buyume / Dark_circle](https://universe.roboflow.com/buyume-ahuro/dark_circle) | darkcircle, spots, pigmentation, acne | 458 | CC BY 4.0 |
| [facial skin monitoring / Facial Skin Monitoring](https://universe.roboflow.com/facial-skin-monitoring/facial-skin-monitoring) | includes Dark Circle, freckle | 996 | CC BY 4.0 |
| [skin condition detection / Dark Circles](https://universe.roboflow.com/skin-condition-detection/dark-circles-19mqw) | dark circles | 1,114 | not shown: check first |

Unzip each export into `data/raw/ml_eval/train/<dataset>/` (git-ignored), so each has
`train/`, `valid/` and `test/` with `_annotations.coco.json`. CC BY 4.0 requires attribution: list the
datasets in `models/SOURCES.md` and the README when the model ships.

Class names are mapped by `NAME_MAP` in `ml/train_skin_signs.py` (e.g. "Dark Circle" -> dark_circles,
"spots"/"pigmentation"/"freckle" -> dark_spots). Classes it does not know are dropped and listed in
the output; add them to `NAME_MAP` if they fit one of our six signs. Never map moles or other lesions
to a skincare concern.

## 2. Train (needs a GPU: Google Colab or Kaggle, both free)

This laptop (i5-1334U, no NVIDIA GPU) would take days. On a free Colab T4 GPU, 60 epochs over about
2,500 images takes roughly 3 to 5 hours (estimate, not measured).

In a Colab notebook (Runtime -> Change runtime type -> T4 GPU):

```
!git clone https://github.com/harsha-516/ai-skincare-product-analyzer.git
%cd ai-skincare-product-analyzer
!pip install -q -r requirements-ml.txt
# upload your COCO zips to Colab (Files panel), then unzip them:
!mkdir -p data/raw/ml_eval/train && cd data/raw/ml_eval/train && unzip -q /content/dark_circle.zip -d dark_circle
!python -I ml/train_skin_signs.py train data/raw/ml_eval/train/dark_circle \
    --source "buyume Dark_circle, CC BY 4.0, https://universe.roboflow.com/buyume-ahuro/dark_circle"
!python -I ml/train_skin_signs.py export
!zip -r skin-signs.zip frontend/public/models/skin-signs report/skin_signs_training.md
```

(Leave out the `--extra-index-url .../whl/cpu` used on this laptop: on Colab, plain `pip` installs the
GPU build of torch 2.8.0.)

Download `skin-signs.zip` and unzip it into the repo root on your computer.

Quick check that the code runs (CPU, minutes, meaningless model):
`python -I ml/train_skin_signs.py train <folder> --max-steps 2 --batch 2 --size 320 --epochs 1`.

## 3. Decide whether it is good enough

Read `report/skin_signs_training.md`: AP@0.5, precision and recall per class on the datasets' test
split. Ship a class only if its precision at score >= 0.5 is reasonable (the acne model's bar was
75% correct among suggestions shown). Remember that these test photos may not look like real selfies.

## 4. Switch it on in the website

1. `frontend/src/ai/skinConcerns.ts`: set `DETECTOR_MODEL = "skin-signs"`. Boxes are then drawn on the
   face and every sign is shown as "checked".
2. Update `backend/tests/test_qa_models.py` (`test_concern_models_present_and_wired` expects no
   detector) and `frontend/tests/concerns.test.ts` ("has no detector until one is trained").
3. Add the model and datasets (with licences and attribution) to `models/SOURCES.md` and the README.
4. Run `npm run build`, the frontend checks, `python -m pytest` and `ruff check .`, and try a selfie.
