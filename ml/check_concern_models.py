"""Check the two skin-sign models the photo step uses (frontend/src/ai/skinConcerns.ts).

    python -I ml/check_concern_models.py DIR     # face photos in DIR (git-ignored, see SOURCES.md)

Writes report/concern_models.md:
  1. Conversion parity: PyTorch float32 vs the int8 ONNX file the website loads, on the photos in
     DIR (detector: same boxes and classes; wrinkle classifier: same top answer).
  2. What the detector and the wrinkle model report on those photos, per class.

This is NOT an accuracy test: the photos have no labels for these signs, and no openly licensed
labelled set for dark spots, eye bags, redness or pores was found. Needs requirements-ml.txt
(plus timm for the detector's ResNet backbone) and the cache made by ml/convert_models.py.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "ml" / "cache"
MODELS = ROOT / "frontend" / "public" / "models"
REPORT = ROOT / "report" / "concern_models.md"
DETECT_MIN = 0.5    # DETECT_MIN in skinConcerns.ts
WRINKLE_MIN = 0.5   # WRINKLE_MIN in skinConcerns.ts


def iou(a, b) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def matched(pt: list, ox: list) -> int:
    """Boxes in `pt` with a same-class box in `ox` overlapping by IoU >= 0.5."""
    used, n = set(), 0
    for lab, _, box in pt:
        for j, (lab2, _, box2) in enumerate(ox):
            if j not in used and lab == lab2 and iou(box, box2) >= 0.5:
                used.add(j)
                n += 1
                break
    return n


def detector_results(files):
    import onnxruntime as ort
    import torch
    from PIL import Image
    from transformers import DetrForObjectDetection, DetrImageProcessor
    from transformers.models.detr.modeling_detr import DetrObjectDetectionOutput

    proc = DetrImageProcessor.from_pretrained(MODELS / "skin-problems")
    pt = DetrForObjectDetection.from_pretrained(CACHE / "skin-problems",
                                                trust_remote_code=False).eval()
    id2label = pt.config.id2label
    sess = ort.InferenceSession(str(MODELS / "skin-problems" / "onnx" / "model_quantized.onnx"))
    names = [i.name for i in sess.get_inputs()]
    rows, seconds = [], []
    for f in files:
        img = Image.open(f).convert("RGB")
        enc = proc(images=img, return_tensors="pt")
        size = torch.tensor([img.size[::-1]])
        with torch.no_grad():
            out_pt = pt(**enc)
        feed = {"pixel_values": enc["pixel_values"].numpy()}
        if "pixel_mask" in names:
            feed["pixel_mask"] = enc["pixel_mask"].numpy()
        t = time.perf_counter()
        logits, boxes = sess.run(["logits", "pred_boxes"], feed)
        seconds.append(time.perf_counter() - t)
        out_ox = DetrObjectDetectionOutput(logits=torch.from_numpy(logits),
                                           pred_boxes=torch.from_numpy(boxes))

        def dets(out):
            r = proc.post_process_object_detection(out, threshold=DETECT_MIN, target_sizes=size)[0]
            return [(id2label.get(int(lab), f"class {int(lab)}"), float(s), b.tolist())
                    for s, lab, b in zip(r["scores"], r["labels"], r["boxes"])]

        rows.append((f.name, dets(out_pt), dets(out_ox)))
    return rows, seconds, int(logits.shape[-1]), id2label


def wrinkle_results(files):
    import numpy as np
    import onnxruntime as ort
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, AutoModelForImageClassification

    proc = AutoImageProcessor.from_pretrained(MODELS / "wrinkles")
    pt = AutoModelForImageClassification.from_pretrained(CACHE / "wrinkles",
                                                         trust_remote_code=False).eval()
    sess = ort.InferenceSession(str(MODELS / "wrinkles" / "onnx" / "model_quantized.onnx"))
    idx = {v.lower(): int(k) for k, v in pt.config.id2label.items()}["wrinkle"]
    rows = []
    for f in files:
        x = proc(images=Image.open(f).convert("RGB"), return_tensors="pt")["pixel_values"]
        with torch.no_grad():
            p_pt = torch.softmax(pt(pixel_values=x).logits, -1)[0].numpy()
        lo = sess.run(None, {sess.get_inputs()[0].name: x.numpy()})[0][0]
        p_ox = np.exp(lo - lo.max()) / np.exp(lo - lo.max()).sum()
        rows.append((f.name, float(p_pt[idx]), float(p_ox[idx])))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("images", type=Path)
    args = ap.parse_args()
    files = sorted(p for p in args.images.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not files:
        sys.exit(f"No images in {args.images}")

    det, seconds, n_logits, id2label = detector_results(files)
    wr = wrinkle_results(files)
    n_pt = sum(len(p) for _, p, _ in det)
    n_ox = sum(len(o) for _, _, o in det)
    n_match = sum(matched(p, o) for _, p, o in det)
    agree = sum((a >= WRINKLE_MIN) == (b >= WRINKLE_MIN) for _, a, b in wr)
    max_diff = max(abs(a - b) for _, a, b in wr)

    lines = [
        "# Skin-sign models: conversion parity and what they report", "",
        "Generated by `ml/check_concern_models.py`. **Not an accuracy test**: the photos have no labels "
        "for these signs (no openly licensed labelled set for dark spots, eye bags, redness or pores "
        "was found), so this only shows that the browser files behave like the originals and what they "
        "report on real faces.", "",
        f"Photos: {len(files)} front-facing portraits (`{args.images.name}`, whole photo, not the "
        "browser's face crop).", "",
        f"Detector output classes (logits): {n_logits} = {len(id2label)} labelled classes + "
        "\"no object\" + unused ids.", "",
        "## 1. Conversion parity (PyTorch float32 vs int8 ONNX)", "",
        "| Model | Check | Result |", "|---|---|---|",
        f"| skin-problems (DETR) | boxes at score >= {DETECT_MIN} found by PyTorch that the int8 "
        f"file also finds (same class, IoU >= 0.5) | {n_match} of {n_pt} (int8 file: {n_ox} boxes) |",
        f"| skin-problems (DETR) | int8 ONNX run time per photo (Python, CPU) | "
        f"{sum(seconds) / len(seconds):.1f} s |",
        f"| wrinkles (ViT) | same yes/no at P(wrinkle) >= {WRINKLE_MIN} | {agree} of {len(wr)} |",
        f"| wrinkles (ViT) | largest P(wrinkle) difference | {max_diff:.3f} |", "",
        "## 2. What they report (int8 files, the ones the website uses)", "",
        "| Photo | Detector boxes (class score) | P(wrinkle) |", "|---|---|---|",
    ]
    for (name, _, ox), (_, _, w) in zip(det, wr):
        boxes = ", ".join(f"{lab} {s:.2f}" for lab, s, _ in sorted(ox, key=lambda d: -d[1])) or "none"
        lines.append(f"| {name} | {boxes} | {w:.2f} |")
    counts: dict[str, int] = {}
    for _, _, ox in det:
        for lab in {d[0] for d in ox}:
            counts[lab] = counts.get(lab, 0) + 1
    lines += ["", "Photos with at least one box, per class: "
              + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none") + ".",
              f"Photos with P(wrinkle) >= {WRINKLE_MIN}: {sum(w >= WRINKLE_MIN for *_, w in wr)} "
              f"of {len(wr)}.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps({"parity_boxes": [n_match, n_pt, n_ox], "wrinkle_agree": [agree, len(wr)]}))


if __name__ == "__main__":
    main()
