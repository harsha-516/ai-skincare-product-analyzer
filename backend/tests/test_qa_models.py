"""Static QA checks for the browser photo step (no browser, no ML packages needed).

Reads frontend/src/ai/skinModel.ts, frontend/src/ai/imageCheck.ts, frontend/package.json and the
model files under frontend/public/models.
"""

import json
import re

import pytest
from conftest import FRONTEND, PUBLIC_MODELS, ROOT, SRC, src_files

SKIN_TS = (SRC / "ai" / "skinModel.ts").read_text(encoding="utf-8")
CHECK_TS = (SRC / "ai" / "imageCheck.ts").read_text(encoding="utf-8")
CONCERNS_TS = (SRC / "ai" / "skinConcerns.ts").read_text(encoding="utf-8")
REPORT = json.loads((ROOT / "report" / "model_evaluation.json").read_text(encoding="utf-8"))
PACKAGE = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
MODELS = PUBLIC_MODELS


def _const(name):
    m = re.search(rf"export const {name}\s*=\s*([0-9.]+|null)\s*;", SKIN_TS)
    assert m, name
    return None if m.group(1) == "null" else float(m.group(1))


def _expected(key):
    t = REPORT[key]["threshold"]
    return t["threshold"] if t else None


def _no_comments(src):
    return re.sub(r"(?m)^\s*//.*$|(?<=\s)//[^\n]*|/\*.*?\*/", "", src, flags=re.S)


def test_thresholds_match_report():
    assert _const("SUGGEST_THRESHOLD_ACNE") == _expected("acne")
    assert _const("SUGGEST_THRESHOLD_SKIN") == _expected("skin_type")


def test_skin_model_skipped_when_threshold_null():
    if _const("SUGGEST_THRESHOLD_SKIN") is None:
        assert "const useSkin = SUGGEST_THRESHOLD_SKIN !== null" in SKIN_TS
        assert 'useSkin ? pipe("skin-type") : Promise.resolve(null)' in SKIN_TS
        assert "MODEL_MB * (useSkin ? 2 : 1)" in SKIN_TS


@pytest.mark.parametrize("src", [SKIN_TS, CHECK_TS, CONCERNS_TS],
                         ids=["skinModel", "imageCheck", "skinConcerns"])
def test_no_network_calls_in_photo_code(src):
    code = _no_comments(src)
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "FormData"):
        assert banned not in code, banned


def test_photo_code_never_uploads_or_stores_the_photo():
    for src in (SKIN_TS, CHECK_TS, CONCERNS_TS):
        code = _no_comments(src)
        for banned in ("localStorage", "sessionStorage", "indexedDB", "toDataURL", "toBlob"):
            assert banned not in code, banned


def test_transformers_env_is_local_only_and_pinned():
    assert "allowRemoteModels = false" in SKIN_TS
    assert 'localModelPath = "/models/"' in SKIN_TS
    assert 'wasmPaths = "/ort/"' in SKIN_TS  # onnxruntime wasm from our own origin
    assert "trust_remote_code" not in SKIN_TS
    assert 'dtype: "q8"' in SKIN_TS  # picks onnx/model_quantized.onnx
    # the library is an npm dependency at an exact version (no CDN import)
    version = PACKAGE["dependencies"]["@huggingface/transformers"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    assert "cdn" not in SKIN_TS.lower() and "jsdelivr" not in SKIN_TS.lower()
    assert 'import("@huggingface/transformers")' in SKIN_TS  # lazy chunk, not in the first load


def test_mediapipe_is_local_pinned_and_lazy():
    version = PACKAGE["dependencies"]["@mediapipe/tasks-vision"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    assert 'const MP_WASM = "/mediapipe/wasm";' in CHECK_TS
    assert 'const MODEL_URL = "/mediapipe/blaze_face_short_range.tflite";' in CHECK_TS
    assert 'import("@mediapipe/tasks-vision")' in CHECK_TS
    tflite = FRONTEND / "public" / "mediapipe" / "blaze_face_short_range.tflite"
    assert tflite.stat().st_size > 50_000


def test_no_static_import_of_the_ml_libraries():
    """Both libraries are big: they must only be pulled in by dynamic import()."""
    for path in src_files():
        code = _no_comments(path.read_text(encoding="utf-8"))
        static = (r"""^\s*import[^;\n]*from\s*["']"""
                  r"""(@huggingface/transformers|@mediapipe/tasks-vision)["']""")
        assert not re.search(static, code, re.M), path.name


def test_acne_mapping_matches_config():
    cfg = json.loads((MODELS / "acne" / "config.json").read_text())
    labels = [cfg["id2label"][str(i)].lower() for i in range(len(cfg["id2label"]))]
    assert labels == ["level -1", "level 0", "level 1", "level 2", "level 3"]
    assert "levelOf(r.label) >= 1" in SKIN_TS  # level 1 or higher counts as acne
    for lab in labels:
        assert f'"{lab}"' in SKIN_TS  # every label has a display name
    skin = json.loads((MODELS / "skin-type" / "config.json").read_text())
    assert sorted(v.lower() for v in skin["id2label"].values()) == ["dry", "normal", "oily"]


def test_model_files_under_limit():
    for name in ("acne", "skin-type"):
        size = (MODELS / name / "onnx" / "model_quantized.onnx").stat().st_size
        assert 1_000_000 < size < 95 * 1024 * 1024
        assert round(size / 1e6) == 89  # MODEL_MB in skinModel.ts
    assert "const MODEL_MB = 89;" in SKIN_TS


def test_concern_models_present_and_wired():
    """The skin-sign models: local int8 files, every detector class mapped, sizes as stated."""
    det = json.loads((MODELS / "skin-problems" / "config.json").read_text())
    assert det["model_type"] == "detr"
    labels = set(det["id2label"].values())
    mapped = set(re.findall(r'^\s*"?([\w-]+)"?: "(\w+)",', CONCERNS_TS, re.M))
    assert labels == {k for k, _ in mapped}, labels ^ {k for k, _ in mapped}
    wr = json.loads((MODELS / "wrinkles" / "config.json").read_text())
    assert sorted(wr["id2label"].values()) == ["non-wrinkle", "wrinkle"]
    assert 'loadPipeline<Detector>("skin-problems", "object-detection")' in CONCERNS_TS
    assert 'loadPipeline<Classifier>("wrinkles")' in CONCERNS_TS
    mb = re.search(r"CONCERN_MODELS_MB = \{ detector: (\d+), wrinkles: (\d+) \}", CONCERNS_TS)
    assert mb, "CONCERN_MODELS_MB"
    for name, stated in (("skin-problems", mb.group(1)), ("wrinkles", mb.group(2))):
        size = (MODELS / name / "onnx" / "model_quantized.onnx").stat().st_size
        assert size < 95 * 1024 * 1024, name  # GitHub rejects files of 100 MB
        assert abs(size / 1e6 - int(stated)) <= 1, (name, size)


def test_concern_cutoffs_match_check_script():
    script = (ROOT / "ml" / "check_concern_models.py").read_text(encoding="utf-8")
    for name in ("DETECT_MIN", "WRINKLE_MIN"):
        ts = re.search(rf"export const {name} = ([0-9.]+);", CONCERNS_TS).group(1)
        py = re.search(rf"^{name} = ([0-9.]+)", script, re.M).group(1)
        assert float(ts) == float(py), name


def test_crop_margin_and_unmarked_crop():
    assert "const CROP_MARGIN = 0.15;" in CHECK_TS
    assert "Math.max(0, " in CHECK_TS and "Math.min(img.naturalWidth" in CHECK_TS
    # the crop is taken from the original image, before the preview box is drawn
    assert CHECK_TS.index("cropFace(img, faceBox") < CHECK_TS.index("strokeRect")
    assert "usable && faceBox" in CHECK_TS  # only exactly one face in a usable photo


def test_report_numbers_match_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    acne, skin = REPORT["acne"], REPORT["skin_type"]
    thr = acne["threshold"]
    pct = lambda x: f"{x * 100:.1f}%"  # noqa: E731
    assert pct(acne["accuracy"]) in readme and pct(skin["accuracy"]) in readme
    assert pct(thr["accuracy"]) in readme and f"{thr['n']}" in readme
    assert pct(acne["majority_baseline"]) in readme


BANNED_COPY = re.compile(r"(?i)accuracy|unreliable|our tests|test (photos|profiles)|in development|"
                         r"open-source model|often wrong|report/|threshold|could not be matched|"
                         r"does(n't| not) publish|not assessed|reference data")


def _visible_text(src: str) -> str:
    """Source without comments and without the threshold constant names (code, not copy)."""
    pattern = (r"(?m)^\s*//.*$|(?<=[\s;,{(])//[^\n]*|/\*.*?\*/|"
               r"SUGGEST_THRESHOLD_\w+|THRESHOLDS?\b")
    return re.sub(pattern, "", src, flags=re.S)


def test_site_copy_has_no_internal_notes():
    """The public site reads like a product: evaluation details live in the README and report."""
    files = [FRONTEND / "index.html", *src_files()]
    for f in files:
        hit = BANNED_COPY.search(_visible_text(f.read_text(encoding="utf-8")))
        assert not hit, f"{f.relative_to(ROOT).as_posix()}: {hit.group(0)!r}"


def test_banned_copy_check_catches_a_planted_phrase():
    assert BANNED_COPY.search(_visible_text("<p>Our tests show the accuracy is low</p>"))
    code = "const SUGGEST_THRESHOLD_ACNE = 0.89; // threshold"
    assert not BANNED_COPY.search(_visible_text(code))
