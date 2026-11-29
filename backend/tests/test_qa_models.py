"""Static QA checks for the browser photo step (no browser, no ML packages needed)."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "frontend" / "assets" / "js"
SKIN_JS = (JS / "skin-model.js").read_text(encoding="utf-8")
CHECK_JS = (JS / "image-check.js").read_text(encoding="utf-8")
REPORT = json.loads((ROOT / "report" / "model_evaluation.json").read_text(encoding="utf-8"))
MODELS = ROOT / "frontend" / "models"


def _const(name):
    m = re.search(rf"export const {name}\s*=\s*([0-9.]+|null)\s*;", SKIN_JS)
    assert m, name
    return None if m.group(1) == "null" else float(m.group(1))


def _expected(key):
    t = REPORT[key]["threshold"]
    return t["threshold"] if t else None


def test_thresholds_match_report():
    assert _const("SUGGEST_THRESHOLD_ACNE") == _expected("acne")
    assert _const("SUGGEST_THRESHOLD_SKIN") == _expected("skin_type")


def test_skin_model_skipped_when_threshold_null():
    if _const("SUGGEST_THRESHOLD_SKIN") is None:
        assert "const useSkin = SUGGEST_THRESHOLD_SKIN !== null" in SKIN_JS
        assert 'useSkin ? pipe("skin-type") : null' in SKIN_JS
        assert "MODEL_MB * (useSkin ? 2 : 1)" in SKIN_JS


@pytest.mark.parametrize("src", [SKIN_JS, CHECK_JS], ids=["skin-model", "image-check"])
def test_no_network_calls_in_photo_code(src):
    code = re.sub(r"//[^\n]*", "", src)
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "FormData"):
        assert banned not in code, banned


def test_transformers_env_is_local_only_and_pinned():
    assert "allowRemoteModels = false" in SKIN_JS
    assert 'localModelPath = "/models/"' in SKIN_JS
    assert "trust_remote_code" not in SKIN_JS
    assert re.search(r'TJS_VERSION = "\d+\.\d+\.\d+"', SKIN_JS)
    assert "@huggingface/transformers@${TJS_VERSION}" in SKIN_JS
    assert 'dtype: "q8"' in SKIN_JS  # picks onnx/model_quantized.onnx


def test_acne_mapping_matches_config():
    cfg = json.loads((MODELS / "acne" / "config.json").read_text())
    labels = [cfg["id2label"][str(i)].lower() for i in range(len(cfg["id2label"]))]
    assert labels == ["level -1", "level 0", "level 1", "level 2", "level 3"]
    assert "levelOf(r.label) >= 1" in SKIN_JS  # level 1 or higher counts as acne
    for lab in labels:
        assert f'"{lab}"' in SKIN_JS  # every label has a display name
    skin = json.loads((MODELS / "skin-type" / "config.json").read_text())
    assert sorted(v.lower() for v in skin["id2label"].values()) == ["dry", "normal", "oily"]


def test_model_files_under_limit():
    for name in ("acne", "skin-type"):
        size = (MODELS / name / "onnx" / "model_quantized.onnx").stat().st_size
        assert 1_000_000 < size < 95 * 1024 * 1024
        assert round(size / 1e6) == 89  # MODEL_MB in skin-model.js
    assert "const MODEL_MB = 89;" in SKIN_JS


def test_crop_margin_and_unmarked_crop():
    assert "const CROP_MARGIN = 0.15;" in CHECK_JS
    assert "Math.max(0, " in CHECK_JS and "Math.min(img.naturalWidth" in CHECK_JS
    # the crop is taken from the original image, before the preview box is drawn
    assert CHECK_JS.index("cropFace(img, faceBox") < CHECK_JS.index("strokeRect")
    assert "usable && faceBox" in CHECK_JS  # only exactly one face in a usable photo


def test_report_numbers_match_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    acne, skin = REPORT["acne"], REPORT["skin_type"]
    thr = acne["threshold"]
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    assert pct(acne["accuracy"]) in readme and pct(skin["accuracy"]) in readme
    assert pct(thr["accuracy"]) in readme and f"{thr['n']}" in readme
    assert pct(acne["majority_baseline"]) in readme


def test_site_copy_has_no_internal_notes():
    """The public site reads like a product: evaluation details live in the README and report."""
    import re
    banned = re.compile(r"(?i)accuracy|unreliable|our tests|test (photos|profiles)|in development|"
                        r"open-source model|often wrong|report/|threshold|could not be matched|"
                        r"does(n't| not) publish|not assessed|reference data")
    js = ROOT / "frontend" / "assets" / "js"
    files = [*(ROOT / "frontend").glob("*.html"), *js.glob("*.js")]
    for f in files:
        text = f.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^\s*//.*$|/\*.*?\*/|SUGGEST_THRESHOLD_\w+|THRESHOLDS?",
                      "", text, flags=re.S)
        hit = banned.search(text)
        assert not hit, f"{f.name}: {hit.group(0)!r}"
