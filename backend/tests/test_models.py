"""Checks on the AI photo models and their evaluation report (no torch needed)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "frontend" / "models"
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
def test_models_served(client, name):
    r = client.get(f"/models/{name}/config.json")
    assert r.status_code == 200
    assert "id2label" in r.json()
    head = client.get(f"/models/{name}/onnx/model_quantized.onnx", headers={"Range": "bytes=0-3"})
    assert head.status_code in (200, 206)


def test_evaluation_report_matches_thresholds():
    """ml/evaluate_models.py --check: report files exist and skin-model.js thresholds match."""
    r = subprocess.run([sys.executable, "-I", str(ROOT / "ml" / "evaluate_models.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
