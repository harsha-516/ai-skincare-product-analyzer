# AI photo models: evaluation

Measured on the int8 ONNX files the website loads (`onnxruntime`, same resize and normalisation as `preprocessor_config.json`). These are research-grade suggestions, not a medical device.

## Datasets used (details in `models/SOURCES.md`)

- **FaceSkinType** (Kaggle `muttaqin1113/faceskintype`, Apache-2.0 tag): 2,813 face photos, folders acne / oily / dry / normal. Used for skin type (the 1,945 oily, dry and normal photos) and for acne yes/no (acne folder vs the other three).
- **Normal/Dry/Oily Skin type** (Kaggle `ritikasinghkatoch/normaldryoily-skin-type`, MIT tag): 112 skin close-ups. Used as a second check for skin type.
- Both are uploads by individuals; the licence is the uploader's tag and the photos' origin is not stated. Neither was shown to be excluded from the models' training data, so the numbers could be optimistic. Neither has skin-tone labels.
- The 3,203-selfie *Scientific Reports* (2026) dataset cannot be used: its authors do not publish the images (GDPR).

## Results

### Skin type, face photos

- FaceSkinType, oily / dry / normal folders. 1945 photos, class counts {'dry': 625, 'normal': 698, 'oily': 622}.
- The model card reports 65% on its own held-out split.
- Accuracy **51.3%**, macro-F1 **0.501**. Always predicting the most common class: 35.9%.
- Per class (precision / recall): dry 0.51 / 0.68; normal 0.66 / 0.29; oily 0.46 / 0.60.
- Confusion matrix (rows true, columns predicted, order ['dry', 'normal', 'oily']): [[423, 52, 150], [206, 200, 292], [198, 50, 374]].
- Expected calibration error 0.085; mean confidence 0.44.

| Confidence | Photos | Accuracy |
|---|---|---|
| 0.4-0.5 | 1295 | 52.6% |
| 0.5-0.6 | 190 | 82.1% |
| 0.6-0.7 | 1 | 100.0% |
| 0.7-0.8 | 0 | - |
| 0.8-0.9 | 0 | - |
| 0.9-1.0 | 0 | - |

### Skin type, close-ups

- Normal/Dry/Oily Skin type close-ups. 112 photos, class counts {'dry': 38, 'normal': 35, 'oily': 39}.
- Accuracy **45.5%**, macro-F1 **0.361**. Always predicting the most common class: 34.8%.
- Per class (precision / recall): dry 0.52 / 0.58; normal 0.00 / 0.00; oily 0.41 / 0.74.
- Confusion matrix (rows true, columns predicted, order ['dry', 'normal', 'oily']): [[22, 0, 16], [10, 0, 25], [10, 0, 29]].
- Expected calibration error 0.053; mean confidence 0.45.

| Confidence | Photos | Accuracy |
|---|---|---|
| 0.4-0.5 | 75 | 44.0% |
| 0.5-0.6 | 15 | 86.7% |
| 0.6-0.7 | 1 | 100.0% |
| 0.7-0.8 | 0 | - |
| 0.8-0.9 | 0 | - |
| 0.9-1.0 | 0 | - |

### Acne yes/no, face photos

- FaceSkinType, acne folder vs the other three. 2813 photos, class counts {'no acne': 1945, 'acne': 868}.
- The model's level 1 or higher counts as acne present. Its level scale (Level -1 to 3) cannot be checked: the data only says acne or not.
- Accuracy **66.9%**, macro-F1 **0.636**. Always predicting the most common class: 69.1%.
- Per class (precision / recall): no acne 0.80 / 0.70; acne 0.47 / 0.60.
- Confusion matrix (rows true, columns predicted, order ['no acne', 'acne']): [[1362, 583], [348, 520]].
- Expected calibration error 0.161; mean confidence 0.83.

| Confidence | Photos | Accuracy |
|---|---|---|
| 0.4-0.5 | 0 | - |
| 0.5-0.6 | 435 | 51.0% |
| 0.6-0.7 | 327 | 48.9% |
| 0.7-0.8 | 282 | 50.7% |
| 0.8-0.9 | 323 | 57.6% |
| 0.9-1.0 | 1446 | 81.0% |

## Chosen thresholds

- `SUGGEST_THRESHOLD_SKIN = null`: no confidence level reached 75% accuracy, so this suggestion is off.
- `SUGGEST_THRESHOLD_ACNE = 0.89`: lowest confidence whose band (+0.1) and all higher bands reach 75% accuracy. At or above it: 82.5% correct on 515 photos (46.7% of them). (Chosen on the 1103 photos the model called acne.)

## Reading the numbers

- **Skin type is only a little better than guessing** and almost never confident (nearly every prediction is under 60%), so no suggestion is shown.
- **Acne is not better than always answering no acne** overall, and its confidence is poorly calibrated. Only its most confident acne calls are shown; they are right about 8 in 10 times on this data.

## Limitations

- Two small, user-uploaded datasets of unknown origin; real selfies will differ.
- The acne class mixes clinical close-ups and ordinary photos.
- No skin-tone (Fitzpatrick / Monk) labels, so accuracy per skin tone is **unknown**; models like these are usually weaker on darker skin tones.
- Suggestions never change the ingredient safety filter or the ranking; they only pre-fill answers the user can change.
- Not a medical device. See a dermatologist for acne or skin concerns.
