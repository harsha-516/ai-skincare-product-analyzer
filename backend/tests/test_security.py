"""Security hardening from the QA review: headers, input caps, https-only links, fetch guards."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import CSP, app, https_only

client = TestClient(app)
PIPELINE = Path(__file__).resolve().parents[2] / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))


@pytest.mark.parametrize("path", ["/", "/analyze.html", "/api/meta"])
def test_security_headers(path):
    h = client.get(path).headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
    assert "Referrer-Policy" in h


def test_csp_has_no_inline_scripts():
    assert "'unsafe-inline'" not in CSP.split("script-src", 1)[1].split(";", 1)[0]


def test_no_inline_event_handlers_in_frontend():
    import re

    root = Path(__file__).resolve().parents[2] / "frontend"
    for f in list(root.glob("*.html")) + list((root / "assets" / "js").glob("*.js")):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"<[^>]+\son[a-z]+\s*=", text), f"inline handler in {f.name}"


def test_body_size_limit():
    r = client.post("/api/recommend", content=b"{" + b" " * 30_000 + b"}",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413


@pytest.mark.parametrize("field,n", [("avoid_ingredients", 51), ("prefer_ingredients", 51),
                                     ("avoid_families", 21)])
def test_profile_list_caps(field, n):
    r = client.post("/api/recommend", json={"skin_type": "oily", field: ["aqua"] * n})
    assert r.status_code == 422


def test_search_query_caps():
    assert client.get("/api/products", params={"q": "a" * 101}).status_code == 422
    r = client.get("/api/products", params={"q": " ".join(["a"] * 49)})
    assert r.status_code == 200


def test_https_only():
    assert https_only("https://beminimalist.co/products/x") == "https://beminimalist.co/products/x"
    for bad in ("javascript:alert(1)", "data:text/html,x", "http://x.com", "", None):
        assert https_only(bad) == ""


def test_safe_image_keeps_only_store_cdn():
    from sources import safe_image

    assert safe_image("https://cdn.shopify.com/a.jpg", "x.com") == "https://cdn.shopify.com/a.jpg"
    assert safe_image("https://evil.example/a.jpg", "x.com") == ""
    assert safe_image("javascript:alert(1)", "x.com") == ""


def test_redirect_guard_blocks_other_hosts():
    import urllib.request

    from fetch_brands import MovedStore, _SameStoreRedirects

    h = _SameStoreRedirects()
    req = urllib.request.Request("https://bareanatomy.com/products.json")
    with pytest.raises(MovedStore):
        h.redirect_request(req, None, 301, "Moved", {}, "https://innovist.com/products.json")
    with pytest.raises(MovedStore):
        h.redirect_request(req, None, 301, "Moved", {}, "http://bareanatomy.com/products.json")
