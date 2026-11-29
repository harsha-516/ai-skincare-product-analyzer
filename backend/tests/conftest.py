"""Shared paths and fixtures for the tests that read the React app (frontend/)."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
SRC = FRONTEND / "src"
DIST = FRONTEND / "dist"
APP_CSS = SRC / "styles" / "app.css"
PUBLIC_MODELS = FRONTEND / "public" / "models"


def src_files() -> list[Path]:
    """Every TypeScript source file of the app (not the tests)."""
    return sorted([*SRC.rglob("*.ts"), *SRC.rglob("*.tsx")])


@pytest.fixture(scope="session")
def dist() -> Path:
    """frontend/dist, or skip: the page-level checks need `cd frontend && npm run build` first."""
    if not (DIST / "index.html").is_file():
        pytest.skip("frontend/dist is missing: run `cd frontend && npm ci && npm run build`")
    return DIST
