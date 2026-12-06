"""Train a skin-sign detector (dark circles, dark spots / pigmentation, redness, pores, wrinkles,
acne) for the photo step, from openly licensed COCO-format datasets. Guide: docs/TRAIN_SKIN_SIGNS.md.

    python -I ml/train_skin_signs.py train DATA_DIR [DATA_DIR ...] --source "name, licence, url" ...
    python -I ml/train_skin_signs.py export            # int8 ONNX -> frontend/public/models/skin-signs

Each DATA_DIR is a Roboflow "COCO" export: train/, valid/ and test/ folders, each holding the images
and _annotations.coco.json. Class names are mapped to ours by NAME_MAP (unknown ones are dropped and
listed). Fine-tunes facebook/detr-resnet-50 (Apache-2.0) with transformers only (no Ultralytics,
which is AGPL-3.0). Writes the model to ml/cache/skin-signs-trained/ and the test-split results to
report/skin_signs_training.md. A GPU is strongly recommended (Colab or Kaggle); see the guide.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ml" / "cache" / "skin-signs-trained"
REPORT = ROOT / "report" / "skin_signs_training.md"
BASE = "facebook/detr-resnet-50"
BASE_REVISION = "1d5f47bd3bdd2c4bbfa585418ffe6da5028b4c0b"

# Our classes, in id order. Must match DETECTOR_LABELS in frontend/src/ai/skinConcerns.ts.
CLASSES = ["dark_spots", "dark_circles", "redness", "pores", "wrinkles", "acne"]
# Dataset class name (lower case, letters only) -> our class. Anything else is dropped.
NAME_MAP = {
    "darkspot": "dark_spots", "darkspots": "dark_spots", "spot": "dark_spots", "spots": "dark_spots",
    "pigmentation": "dark_spots", "hyperpigmentation": "dark_spots", "melasma": "dark_spots",
    "freckle": "dark_spots", "freckles": "dark_spots",
    "darkcircle": "dark_circles", "darkcircles": "dark_circles", "eyebag": "dark_circles",
    "eyebags": "dark_circles", "undereye": "dark_circles",
    "redness": "redness", "skinredness": "redness", "rosacea": "redness",
    "pore": "pores", "pores": "pores", "enlargedpores": "pores", "englargedpores": "pores",
    "blackhead": "pores", "blackheads": "pores",
    "wrinkle": "wrinkles", "wrinkles": "wrinkles", "fineline": "wrinkles", "finelines": "wrinkles",
    "acne": "acne", "pimple": "acne", "pimples": "acne", "whitehead": "acne", "whiteheads": "acne",
}
DETECT_MIN = 0.5   # DETECT_MIN in skinConcerns.ts: the cut-off the test results are reported at


def key(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def load_split(dirs: list[Path], split: str, dropped: dict[str, int]):
    """[(image path, [(class id, x, y, w, h), ...])] from every DATA_DIR/<split>/."""
    items = []
    for d in dirs:
        ann = d / split / "_annotations.coco.json"
        if not ann.exists():
            continue
        coco = json.loads(ann.read_text(encoding="utf-8"))
        cats = {}
        for c in coco["categories"]:
            ours = NAME_MAP.get(key(c["name"]))
            cats[c["id"]] = CLASSES.index(ours) if ours else None
        boxes: dict[int, list] = {}
        for a in coco["annotations"]:
            cid = cats.get(a["category_id"])
            if cid is None:
                name = next(c["name"] for c in coco["categories"] if c["id"] == a["category_id"])
                dropped[name] = dropped.get(name, 0) + 1
                continue
            boxes.setdefault(a["image_id"], []).append((cid, *a["bbox"]))
        for im in coco["images"]:
            items.append((d / split / im["file_name"], boxes.get(im["id"], [])))
    return items


class CocoDetection:
    """Torch-style dataset: image + boxes -> DETR inputs; random horizontal flip when training."""

    def __init__(self, items, processor, train: bool):
        self.items, self.processor, self.train = items, processor, train

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        from PIL import Image, ImageOps

        path, boxes = self.items[i]
        img = Image.open(path).convert("RGB")
        if self.train and random.random() < 0.5:
            img = ImageOps.mirror(img)
            boxes = [(c, img.width - x - w, y, w, h) for c, x, y, w, h in boxes]
        anns = [{"bbox": [x, y, w, h], "category_id": c, "area": w * h, "iscrowd": 0}
                for c, x, y, w, h in boxes]
        enc = self.processor(images=img, annotations={"image_id": i, "annotations": anns},
                             return_tensors="pt")
        return {"pixel_values": enc["pixel_values"][0], "labels": enc["labels"][0]}


def collate(processor):
    def fn(batch):
        enc = processor.pad([b["pixel_values"] for b in batch], return_tensors="pt")
        return {"pixel_values": enc["pixel_values"], "pixel_mask": enc["pixel_mask"],
                "labels": [b["labels"] for b in batch]}
    return fn


def iou(a, b) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def evaluate(model, processor, items, device) -> dict:
    """Per class: AP at IoU 0.5 (all-point interpolation), and precision / recall at DETECT_MIN."""
    import torch
    from PIL import Image

    preds = {c: [] for c in range(len(CLASSES))}   # (score, image index, box)
    gts = {c: {} for c in range(len(CLASSES))}     # image index -> [box]
    model.eval()
    for n, (path, boxes) in enumerate(items):
        img = Image.open(path).convert("RGB")
        for c, x, y, w, h in boxes:
            gts[c].setdefault(n, []).append([x, y, x + w, y + h])
        enc = processor(images=img, return_tensors="pt").to(device)
        with torch.no_grad():
            out = model(**enc)
        r = processor.post_process_object_detection(
            out, threshold=0.05, target_sizes=torch.tensor([img.size[::-1]]))[0]
        for s, lab, b in zip(r["scores"].tolist(), r["labels"].tolist(), r["boxes"].tolist()):
            if lab < len(CLASSES):
                preds[lab].append((s, n, b))
    result = {}
    for c, name in enumerate(CLASSES):
        n_gt = sum(len(v) for v in gts[c].values())
        used: set = set()
        tp, fp, at_cut = [], [], [0, 0]   # at_cut: true / false positives at DETECT_MIN
        for s, n, b in sorted(preds[c], key=lambda p: -p[0]):
            best, j_best = 0.0, None
            for j, g in enumerate(gts[c].get(n, [])):
                v = iou(b, g)
                if v > best and (n, j) not in used:
                    best, j_best = v, j
            hit = best >= 0.5
            if hit:
                used.add((n, j_best))
            tp.append(int(hit))
            fp.append(int(not hit))
            if s >= DETECT_MIN:
                at_cut[0 if hit else 1] += 1
        ap, ctp, cfp, prev_r, prec_env = 0.0, 0, 0, 0.0, []
        points = []
        for t, f in zip(tp, fp):
            ctp, cfp = ctp + t, cfp + f
            points.append((ctp / max(n_gt, 1), ctp / (ctp + cfp)))
        for k in range(len(points) - 1, -1, -1):   # precision envelope
            best_p = max(points[k][1], prec_env[-1] if prec_env else 0.0)
            prec_env.append(best_p)
        prec_env.reverse()
        for (r, _), p in zip(points, prec_env):
            ap += (r - prev_r) * p
            prev_r = r
        result[name] = {
            "test_boxes": n_gt, "ap50": ap if n_gt else None,
            "precision_at_cut": at_cut[0] / sum(at_cut) if sum(at_cut) else None,
            "recall_at_cut": at_cut[0] / n_gt if n_gt else None,
        }
    return result


def train(args) -> None:
    import torch
    from transformers import DetrForObjectDetection, DetrImageProcessor, Trainer, TrainingArguments

    dirs = [Path(d) for d in args.data]
    dropped: dict[str, int] = {}
    splits = {s: load_split(dirs, s, dropped) for s in ("train", "valid", "test")}
    if not splits["train"]:
        sys.exit("No train/_annotations.coco.json found in the data folders.")
    counts = {c: sum(1 for _, bs in splits["train"] for b in bs if b[0] == i)
              for i, c in enumerate(CLASSES)}
    print("images:", {k: len(v) for k, v in splits.items()})
    print("train boxes per class:", counts)
    print("dropped dataset classes (all splits):", dropped or "none")
    if args.dry_run:
        return

    processor = DetrImageProcessor.from_pretrained(
        BASE, revision=BASE_REVISION, size={"shortest_edge": args.size, "longest_edge": args.size * 5 // 3})
    model = DetrForObjectDetection.from_pretrained(
        BASE, revision=BASE_REVISION, num_labels=len(CLASSES),
        id2label=dict(enumerate(CLASSES)), label2id={c: i for i, c in enumerate(CLASSES)},
        ignore_mismatched_sizes=True, use_pretrained_backbone=False, trust_remote_code=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    backbone = [p for n, p in model.named_parameters() if "backbone" in n]
    rest = [p for n, p in model.named_parameters() if "backbone" not in n]
    opt = torch.optim.AdamW([{"params": rest, "lr": args.lr}, {"params": backbone, "lr": args.lr / 10}],
                            weight_decay=1e-4)
    targs = TrainingArguments(
        output_dir=str(OUT / "checkpoints"), num_train_epochs=args.epochs, max_steps=args.max_steps,
        per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
        fp16=device == "cuda", max_grad_norm=0.1, lr_scheduler_type="cosine", warmup_ratio=0.05,
        save_strategy="epoch", save_total_limit=2, logging_steps=25, remove_unused_columns=False,
        dataloader_num_workers=2 if device == "cuda" else 0, report_to=[], eval_strategy="epoch"
        if splits["valid"] else "no", load_best_model_at_end=bool(splits["valid"]),
        metric_for_best_model="eval_loss", greater_is_better=False, seed=0)
    trainer = Trainer(
        model=model, args=targs, data_collator=collate(processor), optimizers=(opt, None),
        train_dataset=CocoDetection(splits["train"], processor, train=True),
        eval_dataset=CocoDetection(splits["valid"], processor, train=False) if splits["valid"] else None)
    ckpts = sorted((OUT / "checkpoints").glob("checkpoint-*"))
    trainer.train(resume_from_checkpoint=bool(args.resume and ckpts))
    model.save_pretrained(OUT)
    processor.save_pretrained(OUT)

    test = splits["test"] or splits["valid"]
    res = evaluate(model.to(device), processor, test, device) if test else {}
    lines = [
        "# Skin-sign detector: training and test results", "",
        f"Generated by `ml/train_skin_signs.py`. Base model `{BASE}` (Apache-2.0, rev "
        f"`{BASE_REVISION[:12]}`), {args.epochs} epochs, image shortest side {args.size} px.", "",
        "Data (licences as given with --source; check each before publishing the model):",
        *[f"* {s}" for s in args.source], "",
        f"Images: train {len(splits['train'])}, valid {len(splits['valid'])}, "
        f"test {len(splits['test'])}{'' if splits['test'] else ' (no test split: valid used)'}.",
        "Train boxes per class: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + ".",
        "Dropped dataset classes: " + (", ".join(f"{k} ({v})" for k, v in dropped.items()) or "none")
        + ".", "",
        f"| Class | Test boxes | AP@0.5 | Precision at score >= {DETECT_MIN} | Recall at score >= "
        f"{DETECT_MIN} |", "|---|---|---|---|---|",
    ]
    fmt = lambda v: "–" if v is None else f"{v * 100:.1f}%"  # noqa: E731
    for c, r in res.items():
        lines.append(f"| {c} | {r['test_boxes']} | {fmt(r['ap50'])} | {fmt(r['precision_at_cut'])} "
                     f"| {fmt(r['recall_at_cut'])} |")
    lines += ["", "Only switch on a class in the website if its precision here is good enough; the "
              "results come from the datasets' own test splits, which may not look like real selfies."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "test_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("\n".join(lines))


def export(_args) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from convert_models import export_detector

    if not (OUT / "model.safetensors").exists():
        sys.exit(f"No trained model in {OUT}: run `train` first (or copy it there from Colab).")
    path = export_detector(OUT, "skin-signs")
    print(f"skin-signs: {path} ({path.stat().st_size / 1e6:.1f} MB)")
    print('Next: set DETECTOR_MODEL = "skin-signs" in frontend/src/ai/skinConcerns.ts (see the guide).')


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("data", nargs="+", help="Roboflow COCO export folders")
    t.add_argument("--source", action="append", default=[],
                   help='one per dataset: "name, licence, url" (goes into the report)')
    t.add_argument("--epochs", type=int, default=60)
    t.add_argument("--max-steps", type=int, default=-1, help="for a quick smoke test")
    t.add_argument("--batch", type=int, default=8)
    t.add_argument("--lr", type=float, default=1e-4)
    t.add_argument("--size", type=int, default=640, help="shortest image side in pixels")
    t.add_argument("--dry-run", action="store_true",
                   help="only list images, boxes per class and dropped classes")
    t.add_argument("--resume", action="store_true",
                   help="continue from the last checkpoint in ml/cache/skin-signs-trained/")
    sub.add_parser("export")
    args = ap.parse_args()
    random.seed(0)
    train(args) if args.cmd == "train" else export(args)


if __name__ == "__main__":
    main()
