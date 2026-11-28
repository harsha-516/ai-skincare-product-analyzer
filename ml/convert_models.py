"""Convert the two open-source skin models to int8 ONNX in the transformers.js layout.

    python -I ml/convert_models.py                 # download, export, quantise
    python -I ml/convert_models.py --parity DIR    # compare PyTorch and int8 ONNX on images in DIR

Models are downloaded untrusted: only the weights, config and preprocessor files are fetched
(no pickles), and trust_remote_code is never enabled.
Needs the packages in requirements-ml.txt.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "ml" / "cache"
OUT = ROOT / "frontend" / "models"
REPORT = ROOT / "report" / "model_conversion.md"
MAX_MB = 95

# Pinned Hub commits (also recorded in models/SOURCES.md).
MODELS = {
    "skin-type": {
        "repo": "dima806/skin_types_image_detection",
        "revision": "5aace4f4df0ba3265a07fbddab12a4ad38e0f6a6",
    },
    "acne": {
        "repo": "imfarzanansari/skintelligent-acne",
        "revision": "f6ac6218b590f518d0a831472c7528b12bd53ae2",
    },
}
ALLOW = ["config.json", "preprocessor_config.json", "model.safetensors"]


def download(name: str) -> Path:
    from huggingface_hub import snapshot_download

    m = MODELS[name]
    dest = CACHE / name
    snapshot_download(m["repo"], revision=m["revision"], local_dir=dest, allow_patterns=ALLOW)
    return dest


def convert(name: str) -> Path:
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from optimum.onnxruntime import ORTModelForImageClassification

    src = CACHE / name
    fp32 = CACHE / f"{name}-onnx"
    model = ORTModelForImageClassification.from_pretrained(src, export=True, trust_remote_code=False)
    model.save_pretrained(fp32)

    dest = OUT / name
    (dest / "onnx").mkdir(parents=True, exist_ok=True)
    target = dest / "onnx" / "model_quantized.onnx"
    quantize_dynamic(fp32 / "model.onnx", target, weight_type=QuantType.QInt8, per_channel=True)
    for f in ("config.json", "preprocessor_config.json"):
        shutil.copy(src / f, dest / f)

    cfg = json.loads((dest / "config.json").read_text())
    assert cfg.get("id2label"), "id2label missing from config.json"
    mb = target.stat().st_size / 1e6
    if mb >= MAX_MB:
        sys.exit(f"STOP: {target} is {mb:.1f} MB, over the {MAX_MB} MB limit (GitHub rejects 100 MB).")
    return target


def load_image(path: Path, size: int, mean, std, rescale: float):
    import numpy as np
    from PIL import Image

    img = Image.open(path).convert("RGB").resize((size, size), Image.BILINEAR)
    a = np.asarray(img, dtype=np.float32) * rescale
    a = (a - np.array(mean, dtype=np.float32)) / np.array(std, dtype=np.float32)
    return a.transpose(2, 0, 1)[None]


def softmax(x):
    import numpy as np

    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def parity(image_dir: Path) -> None:
    import numpy as np
    import onnxruntime as ort
    import torch
    from transformers import AutoModelForImageClassification

    files = sorted(p for p in image_dir.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if len(files) < 50:
        sys.exit(f"Need at least 50 images for the parity check, found {len(files)} in {image_dir}")
    files = files[:: max(1, len(files) // 200)][:200]  # spread over all sub-folders
    lines = [
        "# Model conversion: parity check", "",
        f"PyTorch float32 model vs the int8 ONNX file the website uses, on {len(files)} images from the evaluation data (evenly sampled, test split of huynhnhu213/acne, apache-2.0).",
        "Top-1 agreement must be at least 95%.", "",
        "| Model | ONNX size (MB) | Images | Top-1 agreement | Mean abs. probability difference |",
        "|---|---|---|---|---|",
    ]
    failed = False
    for name in MODELS:
        pre = json.loads((OUT / name / "preprocessor_config.json").read_text())
        size = pre["size"]["height"] if isinstance(pre["size"], dict) else pre["size"]
        mean, std = pre["image_mean"], pre["image_std"]
        rescale = pre.get("rescale_factor", 1 / 255)
        pt = AutoModelForImageClassification.from_pretrained(CACHE / name, trust_remote_code=False).eval()
        onnx_path = OUT / name / "onnx" / "model_quantized.onnx"
        sess = ort.InferenceSession(str(onnx_path))
        agree, diffs = 0, []
        for f in files:
            x = load_image(f, size, mean, std, rescale)
            with torch.no_grad():
                p_pt = softmax(pt(torch.from_numpy(x)).logits.numpy())
            p_ox = softmax(sess.run(None, {sess.get_inputs()[0].name: x})[0])
            agree += int(p_pt.argmax() == p_ox.argmax())
            diffs.append(float(np.abs(p_pt - p_ox).mean()))
        rate = agree / len(files)
        failed |= rate < 0.95
        lines.append(f"| {name} | {onnx_path.stat().st_size / 1e6:.1f} | {len(files)} | "
                     f"{rate * 100:.1f}% ({agree}/{len(files)}) | {np.mean(diffs):.4f} |")
    lines += ["", "Result: " + ("FAILED (below 95% agreement)" if failed else "passed (>= 95% on both models)")]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if failed:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parity", type=Path, metavar="IMAGE_DIR")
    args = ap.parse_args()
    if args.parity:
        parity(args.parity)
        return
    for name in MODELS:
        download(name)
        path = convert(name)
        print(f"{name}: {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
