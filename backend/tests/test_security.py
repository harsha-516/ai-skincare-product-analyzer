"""Security hardening from the QA review: headers, input caps, https-only links, fetch guards."""

import re
import sys
from pathlib import Path

import pytest
from conftest import FRONTEND, src_files
from fastapi.testclient import TestClient

from backend.app.main import CSP, app, https_only

client = TestClient(app)
PIPELINE = Path(__file__).resolve().parents[2] / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))


@pytest.mark.parametrize("path", ["/", "/analyze", "/products/some-id", "/api/meta"])
def test_security_headers(dist, path):
    h = client.get(path).headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
    assert "Referrer-Policy" in h
    assert "camera=()" in h["Permissions-Policy"]


def test_security_headers_on_api_without_a_build():
    h = client.get("/api/meta").headers
    assert h["X-Content-Type-Options"] == "nosniff" and "Content-Security-Policy" in h


def _directive(name):
    m = re.search(rf"(?:^|; ){name} ([^;]*)", CSP)
    assert m, f"CSP has no {name}"
    return m.group(1).split()


def test_csp_has_no_inline_scripts():
    assert "'unsafe-inline'" not in _directive("script-src")
    assert "'unsafe-eval'" not in _directive("script-src")  # only wasm-unsafe-eval for WebAssembly


def test_csp_has_no_third_party_script_connect_or_font_hosts():
    """The React build ships its own scripts, wasm, models and the Archivo font: nothing remote."""
    for name in ("script-src", "connect-src", "font-src", "worker-src", "default-src"):
        for src in _directive(name):
            assert src.startswith("'") or src in ("blob:", "data:"), f"{name} allows {src}"
    assert not re.search(r"jsdelivr|unpkg|cdnjs|googleapis|gstatic|huggingface", CSP)
    assert _directive("style-src") == ["'self'", "'unsafe-inline'"]  # React style props only
    img = _directive("img-src")
    assert [i for i in img if i.startswith("https://")] == ["https://cdn.shopify.com"]


def test_csp_blocks_framing_plugins_and_base_tag_tricks():
    assert _directive("object-src") == ["'none'"]
    assert _directive("base-uri") == ["'none'"]
    assert _directive("frame-ancestors") == ["'none'"]
    assert _directive("form-action") == ["'self'"]


def test_index_html_has_no_inline_scripts_or_handlers():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    _assert_clean_html(html, "frontend/index.html")


def test_built_index_html_has_no_inline_scripts_or_handlers(dist):
    html = (dist / "index.html").read_text(encoding="utf-8")
    _assert_clean_html(html, "frontend/dist/index.html")
    # and the server sends exactly that file for the app routes
    assert client.get("/").text == html


def _assert_clean_html(html, name):
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S):
        assert re.search(r"\bsrc\s*=", m.group(1)), f"inline <script> in {name}"
        assert not m.group(2).strip(), f"script with a body in {name}"
    assert not re.search(r"<[^>]+\son[a-z]+\s*=", html), f"inline handler in {name}"
    assert not re.search(r"javascript:", html, re.I), f"javascript: URL in {name}"


def test_no_inline_event_handlers_in_frontend_source():
    for f in src_files():
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"<[^>]+\son[a-z]+\s*=\s*[\"']", text), f"inline handler in {f.name}"
        assert "dangerouslySetInnerHTML" not in text, f.name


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
