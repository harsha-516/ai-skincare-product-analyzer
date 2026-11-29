"""Evaluate the int8 ONNX models the website uses, on openly licensed labelled photos.

    python -I ml/evaluate_models.py            # run it, write report/model_evaluation.{md,json}
    python -I ml/evaluate_models.py --check    # only check the reports exist and match skinModel.ts

Datasets (see models/SOURCES.md) go in data/raw/ml_eval/<dataset>/ (git-ignored).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "frontend" / "public" / "models"
REPORT_MD = ROOT / "report" / "model_evaluation.md"
REPORT_JSON = ROOT / "report" / "model_evaluation.json"
SKIN_MODEL_JS = ROOT / "frontend" / "src" / "ai" / "skinModel.ts"
EVAL = ROOT / "data" / "raw" / "ml_eval"
FACES = EVAL / "muttaqin-faceskintype" / "x" / "face skin type"   # acne / oily / dry / normal
CROPS = EVAL / "ritika-skintype" / "x" / "data"                   # dry / normal / oily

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


def list_images(folder: Path):
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})


def basic_metrics(y, pred, names):
    import numpy as np
    from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support

    idx = list(range(len(names)))
    prec, rec, _, _ = precision_recall_fscore_support(y, pred, labels=idx, zero_division=0)
    counts = np.bincount(y, minlength=len(names))
    return {
        "n": int(len(y)), "classes": names, "class_counts": counts.tolist(),
        "accuracy": float((pred == y).mean()),
        "macro_f1": float(f1_score(y, pred, labels=idx, average="macro")),
        "majority_baseline": float(counts.max() / len(y)),
        "per_class": {n: {"precision": float(prec[i]), "recall": float(rec[i])}
                      for i, n in enumerate(names)},
        "confusion_matrix": confusion_matrix(y, pred, labels=idx).tolist(),
    }


def eval_skin_folder(root: Path, label: str):
    """Skin type: folders dry / normal / oily (plus the Indonesian names used by the faces set)."""
    import numpy as np

    aliases = {"dry": "dry", "kering": "dry", "normal": "normal", "oily": "oily",
               "berminyak": "oily"}
    names = ["dry", "normal", "oily"]
    files, y = [], []
    for d in sorted(root.iterdir()):
        if d.name in aliases:
            fs = list_images(d)
            files += fs
            y += [names.index(aliases[d.name])] * len(fs)
    y = np.array(y)
    probs = run_model("skin-type", files)
    pred = probs.argmax(1)
    conf = probs.max(1)
    correct = (pred == y).astype(float)
    cal, ece, mean_conf = calibration(conf, correct)
    out = basic_metrics(y, pred, names)
    out.update({"dataset": label, "calibration": cal, "ece": ece, "mean_confidence": mean_conf,
                "threshold": choose_threshold(conf, correct)})
    return out


def eval_acne_faces(root: Path, label: str):
    """Acne yes/no: the berjerawat (acne) folder against oily / dry / normal faces. The model's
    level 1 or higher counts as 'acne present'."""
    import numpy as np

    files, y = [], []
    for d in sorted(root.iterdir()):
        fs = list_images(d)
        files += fs
        y += [1 if d.name == "berjerawat" else 0] * len(fs)
    y = np.array(y)
    probs = run_model("acne", files)
    cfg = json.loads((MODELS / "acne" / "config.json").read_text())
    labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
    present = [i for i, name in enumerate(labels) if name.lower() not in ("level -1", "level 0")]
    p_acne = probs[:, present].sum(axis=1)
    pred = (p_acne >= 0.5).astype(int)
    conf = np.where(pred == 1, p_acne, 1 - p_acne)   # confidence in the yes/no call
    correct = (pred == y).astype(float)
    cal, ece, mean_conf = calibration(conf, correct)
    out = basic_metrics(y, pred, ["no acne", "acne"])
    pos = pred == 1
    out.update({"dataset": label, "calibration": cal, "ece": ece, "mean_confidence": mean_conf,
                # Only a confident "acne present" call produces a suggestion, so the threshold is
                # chosen on those calls alone (their precision), not on "no acne" calls.
                "threshold": choose_threshold(conf[pos], correct[pos]),
                "positive_calls": int(pos.sum())})
    return out


def metrics_block(title, r, note=""):
    pc = r["per_class"]
    lines = [f"### {title}", "",
             f"- {r['dataset']}. {r['n']} photos, class counts {dict(zip(r['classes'], r['class_counts']))}."]
    if note:
        lines.append(f"- {note}")
    lines += [
        f"- Accuracy **{r['accuracy']:.1%}**, macro-F1 **{r['macro_f1']:.3f}**. Always predicting the "
        f"most common class: {r['majority_baseline']:.1%}.",
        "- Per class (precision / recall): " + "; ".join(
            f"{k} {v['precision']:.2f} / {v['recall']:.2f}" for k, v in pc.items()) + ".",
        f"- Confusion matrix (rows true, columns predicted, order {r['classes']}): "
        f"{r['confusion_matrix']}.",
        f"- Expected calibration error {r['ece']:.3f}; mean confidence {r['mean_confidence']:.2f}.",
        "", "| Confidence | Photos | Accuracy |", "|---|---|---|"]
    for c in r["calibration"]:
        acc = "-" if c["accuracy"] is None else f"{c['accuracy']:.1%}"
        lines.append(f"| {c['bucket']} | {c['n']} | {acc} |")
    lines.append("")
    return lines


def threshold_line(name, r):
    th = r["threshold"]
    if th:
        return (f"- `{name} = {th['threshold']}`: lowest confidence whose band (+0.1) and all higher "
                f"bands reach 75% accuracy. At or above it: {th['accuracy']:.1%} correct on "
                f"{th['n']} photos ({th['coverage']:.1%} of them).")
    return f"- `{name} = null`: no confidence level reached 75% accuracy, so this suggestion is off."


def write_reports(res: dict) -> None:
    REPORT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    skin, crops, acne = res["skin_type"], res["skin_type_crops"], res["acne"]
    lines = [
        "# AI photo models: evaluation", "",
        "Measured on the int8 ONNX files the website loads (`onnxruntime`, same resize and "
        "normalisation as `preprocessor_config.json`). These are research-grade suggestions, "
        "not a medical device.", "",
        "## Datasets used (details in `models/SOURCES.md`)", "",
        "- **FaceSkinType** (Kaggle `muttaqin1113/faceskintype`, Apache-2.0 tag): 2,813 face photos, "
        "folders acne / oily / dry / normal. Used for skin type (the 1,945 oily, dry and normal "
        "photos) and for acne yes/no (acne folder vs the other three).",
        "- **Normal/Dry/Oily Skin type** (Kaggle `ritikasinghkatoch/normaldryoily-skin-type`, MIT tag): "
        "112 skin close-ups. Used as a second check for skin type.",
        "- Both are uploads by individuals; the licence is the uploader's tag and the photos' "
        "origin is not stated. Neither was shown to be excluded from the models' training data, so "
        "the numbers could be optimistic. Neither has skin-tone labels.",
        "- The 3,203-selfie *Scientific Reports* (2026) dataset cannot be used: its authors do not "
        "publish the images (GDPR).", "",
        "## Results", ""]
    lines += metrics_block("Skin type, face photos", skin,
                           "The model card reports 65% on its own held-out split.")
    lines += metrics_block("Skin type, close-ups", crops)
    lines += metrics_block("Acne yes/no, face photos", acne,
                           "The model's level 1 or higher counts as acne present. Its level scale "
                           "(Level -1 to 3) cannot be checked: the data only says acne or not.")
    lines += ["## Chosen thresholds", "",
              threshold_line("SUGGEST_THRESHOLD_SKIN", skin),
              threshold_line("SUGGEST_THRESHOLD_ACNE", acne) +
              f" (Chosen on the {acne['positive_calls']} photos the model called acne.)", "",
              "## Reading the numbers", "",
              "- **Skin type is only a little better than guessing** and almost never confident "
              "(nearly every prediction is under 60%), so no suggestion is shown.",
              "- **Acne is not better than always answering no acne** overall, and its confidence "
              "is poorly calibrated. Only its most confident acne calls are shown; they are right "
              "about 8 in 10 times on this data.", "",
              "## Limitations", "",
              "- Two small, user-uploaded datasets of unknown origin; real selfies will differ.",
              "- The acne class mixes clinical close-ups and ordinary photos.",
              "- No skin-tone (Fitzpatrick / Monk) labels, so accuracy per skin tone is **unknown**; "
              "models like these are usually weaker on darker skin tones.",
              "- Suggestions never change the ingredient safety filter or the ranking; they only "
              "pre-fill answers the user can change.",
              "- Not a medical device. See a dermatologist for acne or skin concerns.", ""]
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
            errors.append(f"{name}: skinModel.ts has {got}, report says {expected}")
    return errors


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        errors = check()
        print("\n".join(errors) or "ok")
        sys.exit(1 if errors else 0)
    res = {
        "skin_type": eval_skin_folder(FACES, "FaceSkinType, oily / dry / normal folders"),
        "skin_type_crops": eval_skin_folder(CROPS, "Normal/Dry/Oily Skin type close-ups"),
        "acne": eval_acne_faces(FACES, "FaceSkinType, acne folder vs the other three"),
    }
    write_reports(res)
    print(REPORT_MD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
