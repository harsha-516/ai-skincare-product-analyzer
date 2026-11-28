# AI photo models: evaluation

Measured on the int8 ONNX files the website loads (`onnxruntime`, same resize and normalisation as `preprocessor_config.json`). These are research-grade suggestions, not a medical device.

## Datasets used

- **Acne**: huynhnhu213/acne (test split, Hugging Face, licence tag apache-2.0). 1500 photos (750 acne, 750 non-acne). The dataset has only a yes/no label, so the model's level is collapsed to "level 1 or higher = acne present". **Warning: this dataset is confounded.** Looking at the images, the Acne folder holds watermarked close-ups of skin (Dermnet-style clinical photos) and the Non_Acne folder holds portrait photos of people, so a model can score well by telling close-ups from portraits without judging acne at all. Its original source is not stated on the Hub page and the licence tag is unverified. **The numbers below are therefore NOT valid evidence of accuracy on selfies.** They are reported only because they are the only labelled data we could use; the threshold is a placeholder until real selfie data is evaluated.
- **Skin type (dry / normal / oily)**: **no openly licensed labelled dataset could be obtained**, so this model is **not evaluated by us**. Its model card reports 65% accuracy on its own held-out split. Skin-type suggestions are switched off until it is evaluated (`SUGGEST_THRESHOLD_SKIN = null`).
- The 3,203-selfie *Scientific Reports* (2026) dataset was considered, but its authors do not publish the images (GDPR), so it cannot be used.

## Acne model (binary check, n=1500)

- Accuracy **94.3%**, macro-F1 **0.942**. Always predicting the most common label: 50.0%.
- Acne class: precision 1.00, recall 0.89. Non-acne class: precision 0.90, recall 1.00.
- Confusion matrix (rows true non-acne, acne; columns predicted non-acne, acne): [[750, 0], [86, 664]].
- Expected calibration error 0.031 (mean confidence 0.92).

| Confidence | Photos | Accuracy |
|---|---|---|
| 0.4-0.5 | 0 | - |
| 0.5-0.6 | 68 | 47.1% |
| 0.6-0.7 | 86 | 64.0% |
| 0.7-0.8 | 65 | 83.1% |
| 0.8-0.9 | 113 | 93.8% |
| 0.9-1.0 | 1168 | 99.9% |

## Chosen thresholds

- `SUGGEST_THRESHOLD_ACNE = 0.64`: lowest confidence whose band (+0.1) and all higher bands reach 75% accuracy; at or above it (97.6% on 1394 photos, coverage 92.9%).
- `SUGGEST_THRESHOLD_SKIN = null`: not evaluated (see above).

## Limitations

- One confounded dataset (close-ups vs portraits) with a yes/no label; real accuracy on selfies is **unknown**, and the multi-level severity is not validated.
- Evaluation photos are acne close-ups, not the face crops the website sends, so real accuracy can differ.
- No skin-tone (Fitzpatrick / Monk) labels, so accuracy per skin tone is **unknown**; models like these are usually weaker on darker skin tones.
- Suggestions never change the ingredient safety filter or the ranking; they only pre-fill answers the user can change.
- Not a medical device. See a dermatologist for acne or skin concerns.
