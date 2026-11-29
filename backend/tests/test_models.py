"""Checks on the AI photo models and their evaluation report (no torch needed)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "frontend" / "public" / "models"
EXPECTED_LABELS = {
    "skin-type": {"dry", "normal", "oily"},
    "acne": {"level -1", "level 0", "level 1", "level 2", "level 3"},
}
MAX_BYTES = 95 * 1024 * 1024


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("name", EXPECTED_LABELS)
def test_config_labels(name):
    cfg = json.loads((MODELS / name / "config.json").read_text())
    assert {v.lower() for v in cfg["id2label"].values()} == EXPECTED_LABELS[name]
    assert (MODELS / name / "preprocessor_config.json").exists()


@pytest.mark.parametrize("name", EXPECTED_LABELS)
def test_onnx_file_size(name):
    f = MODELS / name / "onnx" / "model_quantized.onnx"
    assert f.exists()
    assert 1_000_000 < f.stat().st_size < MAX_BYTES  # GitHub rejects files over 100 MB


@pytest.mark.parametrize("name", EXPECTED_LABELS)
def test_models_served(client, dist, name):
    r = client.get(f"/models/{name}/config.json")
    assert r.status_code == 200
    assert "id2label" in r.json()
    head = client.get(f"/models/{name}/onnx/model_quantized.onnx", headers={"Range": "bytes=0-3"})
    assert head.status_code in (200, 206)
    assert client.get(f"/models/{name}/preprocessor_config.json").status_code == 200


def test_built_models_match_the_source_models(dist):
    """npm run build copies public/models into dist unchanged."""
    for name in EXPECTED_LABELS:
        built = dist / "models" / name / "onnx" / "model_quantized.onnx"
        source = MODELS / name / "onnx" / "model_quantized.onnx"
        assert built.stat().st_size == source.stat().st_size


@pytest.mark.parametrize("path,types", [
    ("/mediapipe/blaze_face_short_range.tflite",
     ("application/octet-stream", "application/x-tflite")),
    ("/ort/ort-wasm-simd-threaded.jsep.wasm", ("application/wasm",)),
    ("/ort/ort-wasm-simd-threaded.jsep.mjs", ("text/javascript", "application/javascript")),
])
def test_runtime_files_served_with_sensible_types(client, dist, path, types):
    r = client.get(path)
    assert r.status_code == 200, path
    assert r.headers["content-type"].split(";")[0] in types, (path, r.headers["content-type"])
    assert len(r.content) > 1000


def test_mediapipe_wasm_files_served(client, dist):
    wasm = sorted((dist / "mediapipe" / "wasm").iterdir())
    assert any(p.suffix == ".wasm" for p in wasm)
    for p in wasm:
        r = client.get(f"/mediapipe/wasm/{p.name}")
        assert r.status_code == 200, p.name
        if p.suffix == ".wasm":
            assert r.headers["content-type"].startswith("application/wasm")


def test_ort_files_served_from_our_origin_only(dist):
    """transformers.js loads onnxruntime from /ort/: those files must exist in the build."""
    skin = (ROOT / "frontend" / "src" / "ai" / "skinModel.ts").read_text(encoding="utf-8")
    assert 'wasmPaths = "/ort/"' in skin
    names = {p.name for p in (dist / "ort").iterdir()}
    assert {"ort-wasm-simd-threaded.jsep.wasm", "ort-wasm-simd-threaded.jsep.mjs"} <= names


def test_evaluation_report_matches_thresholds():
    """ml/evaluate_models.py --check: report files exist and skinModel.ts thresholds match."""
    r = subprocess.run([sys.executable, "-I", str(ROOT / "ml" / "evaluate_models.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
