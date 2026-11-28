"""Evaluate the int8 ONNX models the website uses, on openly licensed labelled photos.

    python -I ml/evaluate_models.py            # run it, write report/model_evaluation.{md,json}
    python -I ml/evaluate_models.py --check    # only check the reports exist and match skin-model.js

Datasets (see models/SOURCES.md) go in data/raw/ml_eval/<dataset>/ (git-ignored).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "frontend" / "models"
REPORT_MD = ROOT / "report" / "model_evaluation.md"
REPORT_JSON = ROOT / "report" / "model_evaluation.json"
SKIN_MODEL_JS = ROOT / "frontend" / "assets" / "js" / "skin-model.js"
ACNE_DIR = ROOT / "data" / "raw" / "ml_eval" / "huynhnhu213-acne" / "x" / "dataset-1" / "test"

MIN_ACCURACY = 0.75   # target accuracy among the suggestions we show
MIN_SUPPORT = 30      # a confidence band needs at least this many photos
BUCKETS = [(0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0001)]


def softmax(x):
    import numpy as np

    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def run_model(name: str, files: list[Path]):
    import numpy as np
    import onnxruntime as ort
    from PIL import Image

    pre = json.loads((MODELS / name / "preprocessor_config.json").read_text())
    size = pre["size"]["height"]
    mean = np.array(pre["image_mean"], dtype=np.float32)
    std = np.array(pre["image_std"], dtype=np.float32)
    sess = ort.InferenceSession(str(MODELS / name / "onnx" / "model_quantized.onnx"))
    inp = sess.get_inputs()[0].name
    out = []
    for f in files:
        img = Image.open(f).convert("RGB").resize((size, size), Image.BILINEAR)
        a = (np.asarray(img, dtype=np.float32) * pre["rescale_factor"] - mean) / std
        out.append(softmax(sess.run(None, {inp: a.transpose(2, 0, 1)[None]})[0])[0])
    return np.array(out)


def calibration(conf, correct):
    import numpy as np

    rows, ece = [], 0.0
    for lo, hi in BUCKETS:
        m = (conf >= lo) & (conf < hi)
        n = int(m.sum())
        if n:
            acc, mc = float(correct[m].mean()), float(conf[m].mean())
            ece += n / len(conf) * abs(acc - mc)
        else:
            acc = mc = None
        rows.append({"bucket": f"{lo:.1f}-{min(hi, 1.0):.1f}", "n": n, "accuracy": acc,
                     "mean_confidence": mc})
    return rows, float(ece), float(np.mean(conf))


def choose_threshold(conf, correct):
    """Lowest confidence t such that photos *at* that confidence (the band [t, t + 0.1)) and at
    every higher confidence are right at least MIN_ACCURACY of the time. Judging the band, not
    everything above t, stops the many easy high-confidence photos from hiding a weak band."""
    steps = [round(x * 0.01, 2) for x in range(50, 100)]
    ok = {}
    for t in steps:
        m = (conf >= t) & (conf < t + 0.1)
        ok[t] = int(m.sum()) >= MIN_SUPPORT and float(correct[m].mean()) >= MIN_ACCURACY
    best = None
    for t in reversed(steps):
        if not ok[t]:
            break
        best = t
    if best is None:
        return None
    m = conf >= best
    return {"threshold": best, "accuracy": float(correct[m].mean()),
            "coverage": float(m.mean()), "n": int(m.sum())}


def eval_acne():
    """Binary check: the model's level >= 1 (acne present) against the Acne / Non_Acne folders."""
    import numpy as np
    from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support

    files, y = [], []
    for label, folder in ((1, "Acne"), (0, "Non_Acne")):
        fs = sorted((ACNE_DIR / folder).glob("*.jpg"))
        files += fs
        y += [label] * len(fs)
    y = np.array(y)
    probs = run_model("acne", files)
    cfg = json.loads((MODELS / "acne" / "config.json").read_text())
    labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
    present = [i for i, name in enumerate(labels) if name.lower() not in ("level -1", "level 0")]
    p_acne = probs[:, present].sum(axis=1)
    pred = (p_acne >= 0.5).astype(int)
    conf = np.where(pred == 1, p_acne, 1 - p_acne)   # confidence in the binary call
    correct = (pred == y).astype(float)
    prec, rec, _, _ = precision_recall_fscore_support(y, pred, labels=[0, 1], zero_division=0)
    cal, ece, mean_conf = calibration(conf, correct)
    majority = max(np.mean(y), 1 - np.mean(y))
    return {
        "dataset": "huynhnhu213/acne (test split, Hugging Face, licence tag apache-2.0)",
        "task": "acne present (model level >= 1) vs Acne / Non_Acne folder label",
        "n": int(len(y)), "n_acne": int(y.sum()),
        "accuracy": float(correct.mean()), "macro_f1": float(f1_score(y, pred, average="macro")),
        "majority_baseline": float(majority),
        "per_class": {"non_acne": {"precision": float(prec[0]), "recall": float(rec[0])},
                      "acne": {"precision": float(prec[1]), "recall": float(rec[1])}},
        "confusion_matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
        "calibration": cal, "ece": ece, "mean_confidence": mean_conf,
        "threshold": choose_threshold(conf, correct),
    }


def write_reports(res: dict) -> None:
    REPORT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    a = res["acne"]
    th = a["threshold"]
    pc = a["per_class"]
    lines = [
        "# AI photo models: evaluation", "",
        "Measured on the int8 ONNX files the website loads (`onnxruntime`, same resize and "
        "normalisation as `preprocessor_config.json`). These are research-grade suggestions, "
        "not a medical device.", "",
        "## Datasets used", "",
        f"- **Acne**: {a['dataset']}. {a['n']} photos ({a['n_acne']} acne, "
        f"{a['n'] - a['n_acne']} non-acne). The dataset has only a yes/no label, so the model's "
        "level is collapsed to \"level 1 or higher = acne present\". **Warning: this dataset is "
        "confounded.** Looking at the images, the Acne folder holds watermarked close-ups of "
        "skin (Dermnet-style clinical photos) and the Non_Acne folder holds portrait photos of "
        "people, so a model can score well by telling close-ups from portraits without judging "
        "acne at all. Its original source is not stated on the Hub page and the licence tag "
        "is unverified. **The numbers below are therefore NOT valid evidence of accuracy on "
        "selfies.** They are reported only because they are the only labelled data we could "
        "use; the threshold is a placeholder until real selfie data is evaluated.",
        "- **Skin type (dry / normal / oily)**: **no openly licensed labelled dataset could be "
        "obtained**, so this model is **not evaluated by us**. Its model card reports 65% "
        "accuracy on its own held-out split. Skin-type suggestions are switched off until it "
        "is evaluated (`SUGGEST_THRESHOLD_SKIN = null`).",
        "- The 3,203-selfie *Scientific Reports* (2026) dataset was considered, but its authors "
        "do not publish the images (GDPR), so it cannot be used.", "",
        f"## Acne model (binary check, n={a['n']})", "",
        f"- Accuracy **{a['accuracy']:.1%}**, macro-F1 **{a['macro_f1']:.3f}**. "
        f"Always predicting the most common label: {a['majority_baseline']:.1%}.",
        f"- Acne class: precision {pc['acne']['precision']:.2f}, recall {pc['acne']['recall']:.2f}. "
        f"Non-acne class: precision {pc['non_acne']['precision']:.2f}, "
        f"recall {pc['non_acne']['recall']:.2f}.",
        "- Confusion matrix (rows true non-acne, acne; columns predicted non-acne, acne): "
        f"{a['confusion_matrix']}.",
        f"- Expected calibration error {a['ece']:.3f} (mean confidence {a['mean_confidence']:.2f}).",
        "", "| Confidence | Photos | Accuracy |", "|---|---|---|",
    ]
    for r in a["calibration"]:
        acc = "-" if r["accuracy"] is None else f"{r['accuracy']:.1%}"
        lines.append(f"| {r['bucket']} | {r['n']} | {acc} |")
    lines += ["", "## Chosen thresholds", ""]
    if th:
        lines.append(f"- `SUGGEST_THRESHOLD_ACNE = {th['threshold']}`: lowest confidence whose band (+0.1) and all higher bands reach "
                     f"75% accuracy; at or above it ({th['accuracy']:.1%} on {th['n']} photos, "
                     f"coverage {th['coverage']:.1%}).")
    else:
        lines.append("- `SUGGEST_THRESHOLD_ACNE = null`: no confidence level reached 75% "
                     "accuracy, so acne suggestions are off.")
    lines += [
        "- `SUGGEST_THRESHOLD_SKIN = null`: not evaluated (see above).", "",
        "## Limitations", "",
        "- One confounded dataset (close-ups vs portraits) with a yes/no label; real accuracy on "
        "selfies is **unknown**, and the multi-level severity is not validated.",
        "- Evaluation photos are acne close-ups, not the face crops the website sends, so real "
        "accuracy can differ.",
        "- No skin-tone (Fitzpatrick / Monk) labels, so accuracy per skin tone is **unknown**; "
        "models like these are usually weaker on darker skin tones.",
        "- Suggestions never change the ingredient safety filter or the ranking; they only "
        "pre-fill answers the user can change.",
        "- Not a medical device. See a dermatologist for acne or skin concerns.", "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def js_threshold(name: str):
    text = SKIN_MODEL_JS.read_text(encoding="utf-8")
    m = re.search(rf"export const {name}\s*=\s*([0-9.]+|null)\s*;", text)
    if not m:
        raise ValueError(f"{name} not found in {SKIN_MODEL_JS}")
    return None if m.group(1) == "null" else float(m.group(1))


def check() -> list[str]:
    errors = [f"missing {p.relative_to(ROOT)}" for p in (REPORT_MD, REPORT_JSON) if not p.exists()]
    if errors:
        return errors
    res = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    want = {"SUGGEST_THRESHOLD_ACNE": (res.get("acne") or {}).get("threshold"),
            "SUGGEST_THRESHOLD_SKIN": (res.get("skin_type") or {}).get("threshold")}
    for name, t in want.items():
        expected = t["threshold"] if t else None
        got = js_threshold(name)
        if got != expected:
            errors.append(f"{name}: skin-model.js has {got}, report says {expected}")
    return errors


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        errors = check()
        print("\n".join(errors) or "ok")
        sys.exit(1 if errors else 0)
    res = {"acne": eval_acne(), "skin_type": {"evaluated": False, "threshold": None}}
    write_reports(res)
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
