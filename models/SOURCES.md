# Sources of the AI photo models and evaluation data

Downloaded 2026-11-28. Models were fetched as weights + config only (no pickles) and never run
with `trust_remote_code`.

## Models (converted to int8 ONNX by `ml/convert_models.py`)

| Job | Hub repo | Commit | Licence | Model card |
|---|---|---|---|---|
| Skin type (dry, normal, oily) | `dima806/skin_types_image_detection` | `5aace4f4df0ba3265a07fbddab12a4ad38e0f6a6` | Apache-2.0 | https://huggingface.co/dima806/skin_types_image_detection |
| Acne level (Level -1 ... Level 3, 5 classes in its config) | `imfarzanansari/skintelligent-acne` | `f6ac6218b590f518d0a831472c7528b12bd53ae2` | MIT | https://huggingface.co/imfarzanansari/skintelligent-acne |

Note: the acne model's `config.json` has five classes (Level -1 to Level 3), not six.

Added 2026-12-06 for the "other skin signs" card of the photo step (`frontend/src/ai/skinConcerns.ts`):

| Job | Hub repo | Commit | Licence | Model card |
|---|---|---|---|---|
| Wrinkles (wrinkle / non-wrinkle) | `imfarzanansari/skintelligent-wrinkles` | `32ddddd41a7e035bbe3abbe4510e0a0ca4b6fb12` | MIT | https://huggingface.co/imfarzanansari/skintelligent-wrinkles |

Tried on 2026-12-06 (the DETR detector was put back in the photo step on the owner's request; its problem below is unchanged):

| Hub repo | Commit | Why not |
|---|---|---|
| `Doha000/detr-skin-problems` (DETR: acne, blackheads, dark spots, enlarged pores, eye bags, redness, whiteheads, wrinkles) | `4f83622a73625a5a7d5b7d89ce974d04e923e64e` | No licence, empty model card, no named training data. Broken: every one of its 100 queries returns the box [1, 1, 1, 1] (the whole lower-right of the image) at about 100% confidence, on every photo, under transformers 4.53 and 5.0 (which saved it). Its `config_skin.json` claims test mAP 0.83; that cannot be reproduced. |
| `zikabyte/skin-problem-detection-demo` (YOLO26n: mole, acne, rosacea, wrinkle) | `84ef8b3ecbec9507282755e97fe802dab690575e` | The card says CC BY 4.0 (its dataset), but the ONNX file's metadata says AGPL-3.0 (Ultralytics), which does not fit this MIT project. On 15 test faces it found only a few acne-like bumps (scores 0.25 to 0.43), already covered by the acne model. Only `model.onnx` was downloaded (no pickle). |

Check photos (no labels, used only to run the models locally; git-ignored under `data/raw/ml_eval/`, never
redistributed):
* `unidata-preview/`: the free 15-person preview of `UniDataPro/facial-skin-condition-dataset`
  (https://huggingface.co/datasets/UniDataPro/facial-skin-condition-dataset, rev
  `3a1fb8a1abe1e492d63d99861746223a954d21f1`, CC BY-NC-ND 4.0), front photos only.
* `commons-older/`: 4 portraits of older adults from Wikimedia Commons (CC BY-SA 4.0, CC BY 2.0 and "no
  restrictions" Flickr Commons files), for the wrinkle check.

Results: `report/concern_models.md`. A detector for dark circles, pigmentation, redness and pores can be
trained with `ml/train_skin_signs.py` (base `facebook/detr-resnet-50`, Apache-2.0, commit
`1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b`); see `docs/TRAIN_SKIN_SIGNS.md`.

## Evaluation data

| Dataset | Used? | Licence | Size / labels | Notes |
|---|---|---|---|---|
| `huynhnhu213/acne` (https://huggingface.co/datasets/huynhnhu213/acne, rev `c97d168f82ba47d4ff4f40d8dfce1fde78d7a6e5`) | Yes (acne model, binary check; also images for the conversion parity check) | `apache-2.0` (Hub licence tag only; the page gives no original source) | 10,000 photos, folders Acne / Non_Acne, test split 1,500 | Provenance unstated and licence tag unverified (images look like scraped Dermnet clinical photos and portraits of public figures). Confounded: Acne = skin close-ups, Non_Acne = portraits. Images are git-ignored, not redistributed. |
| "Do not smile when acquiring consumer selfies..." (Scientific Reports 16, 24546, 2026; https://www.nature.com/articles/s41598-026-65514-4) | No | Article CC BY 4.0 | 3,203 selfies, 8 cosmetic features | Authors state the images cannot be openly distributed (GDPR); nothing to download. |
| ACNE04 re-uploads on the Hub (`Layered-Labs/ACNE04` etc.) | No | `other` | acne grades 0-3 | Licence not clear enough. |
| `parmod0126/skin-type-dataset`, `akage99/skin_type_classification`, `Prajantha/skintype2` | No | apache-2.0 / unknown / none | skin type | Repos contain no images, or no licence. |
| Kaggle, Roboflow Universe, Zenodo skin-type or acne-severity sets | Not downloaded | varies | - | Need a login or an API key; see report/model_evaluation.md for what is missing. |

Downloaded 2026-11-29 through the Kaggle MCP server:

| Dataset | Used for | Licence (Kaggle tag) | Size / labels |
|---|---|---|---|
| `muttaqin1113/faceskintype` (https://www.kaggle.com/datasets/muttaqin1113/faceskintype) | skin type and acne evaluation | Apache 2.0 | 2,813 face photos: berjerawat (acne) 868, berminyak (oily) 622, kering (dry) 625, normal 698 |
| `ritikasinghkatoch/normaldryoily-skin-type` (https://www.kaggle.com/datasets/ritikasinghkatoch/normaldryoily-skin-type) | skin type, second check | MIT | 112 close-ups (38 dry, 35 normal, 39 oily) |

Both are individual uploads with no stated photo origin. Images are git-ignored under `data/raw/ml_eval/`. Not checked: whether they overlap the models' training data. No skin-tone labels.

The `huynhnhu213/acne` set is now used only for the conversion parity check (it is confounded: close-ups vs portraits).

## Face detector (browser photo check)

| File | Source | Licence | SHA-256 |
|---|---|---|---|
| `frontend/public/mediapipe/blaze_face_short_range.tflite` | Google MediaPipe BlazeFace short-range, float16 v1 (https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite), downloaded 2026-11-29 | Apache-2.0 | `b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f` |

Served from our own origin so the site no longer loads it from Google Cloud Storage. It is read as data by MediaPipe in the browser; nothing downloaded is executed by our tooling.
