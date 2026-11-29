"""QA tests for the HTTP API contract and input validation (TestClient, no server)."""

import re

import pytest
from fastapi.testclient import TestClient

from backend.app.catalogue import get_catalogue
from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


PROFILE = {"skin_type": "oily"}

SUMMARY_KEYS = {"id", "name", "brand", "category", "price", "mrp", "effective_price",
                "discount_pct", "size", "url", "image", "store", "in_stock", "rating", "reviews",
                "skin_types", "families", "completeness", "has_full_list", "ingredient_count",
                "key_actives", "fragrance_free"}


# --------------------------------------------------------------------------- happy paths
def test_health_shape(client):
    d = client.get("/api/health").json()
    assert d["status"] == "ok" and d["products"] == len(get_catalogue().products)


def test_meta_shape(client):
    m = client.get("/api/meta").json()
    for k in ("products", "brands", "ingredients", "price_min", "price_max", "currency",
              "brand_counts", "categories", "concerns", "families", "concern_counts"):
        assert k in m
    assert m["price_min"] <= m["price_max"]
    assert set(m["concern_counts"]) == set(m["concerns"])


def test_products_list_shape(client):
    d = client.get("/api/products").json()
    assert {"total", "page", "page_size", "corrected_to", "items"} <= set(d)
    assert len(d["items"]) == 24 and d["total"] == len(get_catalogue().products)
    assert SUMMARY_KEYS <= set(d["items"][0])


def test_product_detail_shape(client):
    pid = client.get("/api/products").json()["items"][0]["id"]
    d = client.get(f"/api/products/{pid}").json()
    assert SUMMARY_KEYS <= set(d)
    for k in ("claims", "description", "variants", "shop_links", "concerns", "ingredients",
              "similar"):
        assert k in d


def test_ingredients_list_and_detail_shape(client):
    d = client.get("/api/ingredients").json()
    assert d["total"] > 0 and len(d["items"]) == 40
    key = d["items"][0]["key"]
    one = client.get(f"/api/ingredients/{key}").json()
    assert one["key"] == key and "top_products" in one and "family_labels" in one
    assert client.get(f"/api/ingredients/{key.upper()}").status_code == 200


def test_recommend_shape(client):
    r = client.post("/api/recommend", json=PROFILE)
    assert r.status_code == 200
    d = r.json()
    assert {"total", "eligible", "excluded", "results"} <= set(d)
    assert len(d["results"]) <= 5
    for x in d["results"]:
        assert {"product", "score", "parts", "reasons", "warnings"} <= set(x)


# --------------------------------------------------------------------------- pagination
@pytest.mark.parametrize("params", [
    {"page": 0}, {"page": -1}, {"page": "x"}, {"page": 1.5}, {"page_size": 0},
    {"page_size": -5}, {"page_size": 101}, {"page_size": "abc"}, {"max_price": -1},
    {"max_price": "abc"}, {"sort": "bogus"},
])
def test_products_bad_params_are_422(client, params):
    assert client.get("/api/products", params=params).status_code == 422


def test_products_huge_page_is_empty_not_error(client):
    d = client.get("/api/products", params={"page": 10**9}).json()
    assert d["items"] == [] and d["total"] > 0
    assert client.get("/api/products", params={"page": 10**30}).status_code in (200, 422)


def test_products_page_size_bounds_ok(client):
    assert len(client.get("/api/products", params={"page_size": 1}).json()["items"]) == 1
    assert len(client.get("/api/products", params={"page_size": 100}).json()["items"]) == 100


def test_products_pages_do_not_overlap(client):
    a = client.get("/api/products", params={"page_size": 10}).json()["items"]
    b = client.get("/api/products", params={"page_size": 10, "page": 2}).json()["items"]
    assert not {p["id"] for p in a} & {p["id"] for p in b}


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": -1}, {"limit": 201}, {"limit": "x"}, {"offset": -1},
    {"offset": "x"}, {"limit": 1.5},
])
def test_ingredients_bad_params_are_422(client, params):
    assert client.get("/api/ingredients", params=params).status_code == 422


def test_ingredients_offset_beyond_end(client):
    d = client.get("/api/ingredients", params={"offset": 10**9}).json()
    assert d["items"] == [] and d["total"] > 0


# --------------------------------------------------------------------------- search
SEARCHES = [
    '"', "'", '""', "*", "**", "-", "--", "NEAR", "NEAR(a b)", "AND", "OR", "NOT", "a AND",
    "(", ")", "((", "a:b", "name:foo", "^", "{", "}", "%", "_", "\\", ";", "--; DROP TABLE x",
    "' OR 1=1 --", "niacinamide*", "-niacinamide", '"niacinamide', "vitamin c", "\x00",
    "null\x00byte", "\u00e9\u00e8", "\u65e5\u672c\u8a9e", "\U0001f600", "\u0928\u093f\u092f\u093e",
    "a" * 10000, "word " * 2000, " ", "   ", "\t\n", "ß", "İ", "\u202e", "+-*/", "a*b", "a-b",
]


@pytest.mark.parametrize("q", SEARCHES)
def test_search_never_500s(client, q):
    r = client.get("/api/products", params={"q": q})
    # Queries over 100 characters are rejected (422) by design; nothing may give a 500.
    assert r.status_code == (422 if len(q) > 100 else 200), (q[:30], r.text[:200])
    if r.status_code != 200:
        return
    d = r.json()
    assert d["total"] >= len(d["items"])


def test_search_symbols_only_returns_no_hits_or_all(client):
    # q with no word characters has no search terms; must still be a valid response
    d = client.get("/api/products", params={"q": "***"}).json()
    assert isinstance(d["items"], list)


def test_search_relevance_sort(client):
    r = client.get("/api/products", params={"q": "serum", "sort": "relevance"})
    assert r.status_code == 200 and r.json()["total"] > 0


def test_search_unknown_word_has_no_results(client):
    d = client.get("/api/products", params={"q": "zzzqqqxxyy"}).json()
    assert d["total"] == 0 and d["items"] == []


def test_ingredient_search_special_chars(client):
    for q in ['"', "*", "%", "_", "'", "(", "\\", "a" * 5000, "\u65e5\u672c", "\x00"]:
        assert client.get("/api/ingredients", params={"q": q}).status_code == 200, q[:10]


def test_filters_with_unknown_values_return_empty(client):
    for p in ({"category": "nope"}, {"concern": "nope"}, {"skin_type": "nope"},
              {"brand": ["nope"]}):
        d = client.get("/api/products", params=p)
        assert d.status_code == 200 and d.json()["total"] == 0
    assert client.get("/api/products", params={"avoid": ["nope"]}).status_code == 200
    assert client.get("/api/ingredients", params={"family": "nope"}).json()["total"] == 0
    assert client.get("/api/ingredients", params={"concern": "nope"}).json()["total"] == 0


@pytest.mark.parametrize("sort", ["featured", "price_asc", "price_desc", "discount", "relevance"])
def test_sorts(client, sort):
    d = client.get("/api/products", params={"sort": sort, "page_size": 100}).json()
    prices = [p["effective_price"] for p in d["items"]]
    if sort == "price_asc":
        assert prices == sorted(prices)
    if sort == "price_desc":
        assert prices == sorted(prices, reverse=True)


# --------------------------------------------------------------------------- not found
@pytest.mark.parametrize("path", [
    "/api/products/does-not-exist", "/api/products/%00", "/api/products/%27", "/api/products/..",
    "/api/products/a%2Fb", "/api/ingredients/does-not-exist", "/api/ingredients/%00",
    "/api/ingredients/%E6%97%A5", "/api/nope", "/api/products/x/y", "/api/", "/api",
    "/api/health/extra",
])
def test_unknown_resources_are_404(client, path):
    assert client.get(path).status_code == 404, path


def test_unknown_api_404_is_json(client):
    r = client.get("/api/nope")
    assert r.json() == {"detail": "Not found"}


@pytest.mark.parametrize("method, path", [("post", "/api/products"), ("put", "/api/health"),
                                           ("delete", "/api/products/x"),
                                           ("get", "/api/recommend")])
def test_wrong_method_is_4xx(client, method, path):
    assert getattr(client, method)(path).status_code in (404, 405)


# --------------------------------------------------------------------------- recommend
def post(client, **patch):
    return client.post("/api/recommend", json={**PROFILE, **patch})


def test_recommend_missing_fields(client):
    assert client.post("/api/recommend", json={}).status_code == 422
    assert client.post("/api/recommend", json={"budget_max": 500}).status_code == 422


def test_recommend_bad_body(client):
    for kw in ({"content": b"not json", "headers": {"content-type": "application/json"}},
               {"content": b"", "headers": {"content-type": "application/json"}},
               {"content": b"[]", "headers": {"content-type": "application/json"}},
               {"content": b"null", "headers": {"content-type": "application/json"}},
               {"content": b"\xff\xfe", "headers": {"content-type": "application/json"}},
               {"data": {"skin_type": "oily"}}):
        assert client.post("/api/recommend", **kw).status_code == 422, kw


@pytest.mark.parametrize("patch", [
    {"skin_type": 5}, {"skin_type": None}, {"skin_type": ["oily"]}, {"skin_type": ""},
    {"skin_type": "purple"}, {"sensitivity": "medium"}, {"sensitivity": None},
    {"concerns": "acne"}, {"concerns": [1]}, {"concerns": [None]}, {"concerns": {"a": 1}},
    {"category": 5}, {"category": None}, {"budget_min": "abc"}, {"budget_max": "abc"},
    {"budget_min": None}, {"budget_max": None}, {"budget_min": [1]}, {"budget_max": {}},
    {"limit": 0}, {"limit": -1}, {"limit": 51}, {"limit": 10**9}, {"limit": "x"},
    {"limit": 1.5}, {"limit": None}, {"avoid_families": "fragrance"}, {"avoid_families": [1]},
    {"avoid_ingredients": "x"}, {"prefer_ingredients": 5},
])
def test_recommend_wrong_types_are_422(client, patch):
    assert post(client, **patch).status_code == 422, patch


@pytest.mark.parametrize("patch", [
    {"concerns": ["nope"]}, {"avoid_families": ["nope"]}, {"category": "nope"},
    {"avoid_ingredients": ["nope"]}, {"prefer_ingredients": ["nope"]},
    {"budget_min": 500, "budget_max": 100}, {"budget_min": -1}, {"budget_max": -1},
    {"budget_min": -10, "budget_max": -5}, {"concerns": ["acne"] * 5},
])
def test_recommend_invalid_values_are_422_with_errors(client, patch):
    r = post(client, **patch)
    assert r.status_code == 422
    assert r.json()["detail"]["errors"]


@pytest.mark.parametrize("raw", ['{"skin_type":"oily","budget_max":NaN}',
                                 '{"skin_type":"oily","budget_max":Infinity}',
                                 '{"skin_type":"oily","budget_min":-Infinity}',
                                 '{"skin_type":"oily","budget_max":1e999}'])
def test_recommend_non_finite_budget_is_rejected(client, raw):
    r = client.post("/api/recommend", content=raw, headers={"content-type": "application/json"})
    assert r.status_code == 422, raw


def test_recommend_empty_lists_and_defaults(client):
    r = post(client, concerns=[], avoid_families=[], avoid_ingredients=[], prefer_ingredients=[])
    assert r.status_code == 200 and r.json()["eligible"] > 0


def test_recommend_extra_fields_ignored(client):
    r = post(client, hacker="x", __proto__={"a": 1}, limit=3)
    assert r.status_code == 200 and len(r.json()["results"]) <= 3


def test_recommend_limit_bounds(client):
    assert len(post(client, limit=1).json()["results"]) == 1
    assert len(post(client, limit=50).json()["results"]) <= 50


def test_recommend_budget_edge_values(client):
    assert post(client, budget_min=0, budget_max=0).status_code == 200
    assert post(client, budget_min=100, budget_max=100).status_code == 200
    r = post(client, budget_min=0, budget_max=10**12)
    assert r.status_code == 200 and r.json()["eligible"] > 0


def test_recommend_numeric_strings_and_ints(client):
    assert post(client, budget_max="500").status_code == 200
    assert post(client, budget_max=500).status_code == 200


def test_recommend_unicode_and_long_values_do_not_500(client):
    assert post(client, category="\u65e5\u672c").status_code == 422
    assert post(client, avoid_ingredients=["a" * 100000]).status_code in (413, 422)
    assert post(client, concerns=["\x00"]).status_code == 422


def test_recommend_valid_all_concerns_categories(client):
    cat = get_catalogue()
    for c in list(cat.concerns)[:4]:
        assert post(client, concerns=[c]).status_code == 200
    for c in cat.categories:
        assert post(client, category=c).status_code == 200
    for f in cat.families:
        assert post(client, avoid_families=[f]).status_code == 200


def test_recommend_budget_respected(client):
    d = post(client, budget_min=200, budget_max=400, limit=50).json()
    for x in d["results"]:
        assert 200 <= x["product"]["effective_price"] <= 400


# --------------------------------------------------------------------------- static files
# These run against the built React app (frontend/dist) and are skipped when it is not built.
SPA_ROUTES = ["/", "/analyze", "/products", "/products/some-product-id", "/ingredients",
              "/ingredients/niacinamide", "/does-not-exist", "/products/a/b/c"]
LEGACY_URLS = ["/index.html", "/analyze.html", "/products.html", "/product.html?id=x",
               "/ingredients.html", "/ingredient.html?key=aqua"]


@pytest.mark.parametrize("path", SPA_ROUTES + LEGACY_URLS)
def test_frontend_pages_served(client, dist, path):
    r = client.get(path)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert r.headers.get("cache-control") == "no-cache"
    assert '<div id="root">' in r.text
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_app_routes_all_return_the_same_index_html(client, dist):
    index = (dist / "index.html").read_text(encoding="utf-8")
    for path in SPA_ROUTES:
        assert client.get(path).text == index, path


def test_index_html_references_files_that_exist(client, dist):
    html = client.get("/").text
    refs = re.findall(r"""(?:src|href)=["'](/assets/[^"']+)["']""", html)
    assert any(r.endswith(".js") for r in refs) and any(r.endswith(".css") for r in refs)
    for ref in refs:
        assert client.get(ref).status_code == 200, ref


def test_unknown_api_path_is_json_404_not_the_app(client, dist):
    for path in ("/api/nope", "/api/products/x/y/z", "/api/"):
        r = client.get(path)
        assert r.status_code == 404, path
        assert r.headers["content-type"].startswith("application/json"), path
        assert "detail" in r.json()


def test_hashed_assets_are_immutable_and_cached(client, dist):
    files = sorted(p for p in (dist / "assets").iterdir() if p.is_file())
    assert any(p.suffix == ".js" for p in files)
    for p in files:
        r = client.get(f"/assets/{p.name}")
        assert r.status_code == 200, p.name
        assert r.headers["cache-control"] == "public, max-age=31536000, immutable", p.name
    js = next(p for p in files if p.suffix == ".js")
    assert "javascript" in client.get(f"/assets/{js.name}").headers["content-type"]


@pytest.mark.parametrize("path", [
    "/assets/missing.js", "/assets/missing.css", "/models/missing.json",
    "/mediapipe/missing.wasm", "/ort/missing.mjs"])
def test_missing_static_file_is_404_not_html(client, dist, path):
    r = client.get(path)
    assert r.status_code == 404
    assert "text/html" not in r.headers["content-type"]
    assert "immutable" not in r.headers.get("cache-control", "")


def test_models_and_wasm_are_revalidated_not_immutable(client, dist):
    for path in ("/models/acne/config.json", "/mediapipe/blaze_face_short_range.tflite"):
        assert client.get(path).headers["cache-control"] == "no-cache", path


def test_post_to_app_routes_is_rejected(client, dist):
    assert client.post("/analyze", json={}).status_code in (404, 405)


TRAVERSAL = [
    "/../README.md", "/%2e%2e/README.md", "/%2e%2e%2fREADME.md", "/..%2fREADME.md",
    "/../backend/app/main.py", "/%2e%2e/backend/app/main.py", "/..\\README.md",
    "/%2e%2e%5cREADME.md", "/....//README.md", "/%252e%252e/README.md",
    "/assets/../../README.md", "/assets/%2e%2e/%2e%2e/backend/app/main.py", "/%00",
    "/index.html%00", "/C:/Windows/win.ini", "/..%5c..%5cWindows/win.ini", "/data/skincare.db",
    "/CLAUDE.md", "/.git/config", "/backend/app/main.py", "/..%2f..%2fCLAUDE.md",
    "/%2e%2e/%2e%2e/CLAUDE.md", "/models/../../../README.md",
    "/models/%2e%2e/%2e%2e/%2e%2e/CLAUDE.md",
    "/mediapipe/..%2f..%2f..%2fbackend/app/main.py", "/ort/%2e%2e%2f%2e%2e%2f%2e%2e%2fCLAUDE.md",
    "/package.json", "/vite.config.ts", "/src/main.tsx", "/node_modules/react/package.json",
]


@pytest.mark.parametrize("path", TRAVERSAL)
def test_path_traversal_cannot_leave_dist(client, dist, path):
    """A traversal attempt gets either an error or the harmless app shell, never another file."""
    r = client.get(path)
    assert r.status_code in (200, 400, 404), (path, r.status_code)
    if r.status_code == 200:
        assert r.text == (dist / "index.html").read_text(encoding="utf-8"), path
    assert "SkinAnalyzer API" not in r.text and "[fonts]" not in r.text
    assert "SQLite format" not in r.content[:20].decode("latin1")


def test_traversal_does_not_leak_known_files(client, dist):
    root = dist.parents[1]
    secrets = [
        (root / "README.md").read_text(encoding="utf-8", errors="ignore")[:200],
        (root / "CLAUDE.md").read_text(encoding="utf-8", errors="ignore")[:200],
        (root / "backend" / "app" / "main.py").read_text(encoding="utf-8")[:200],
    ]
    for path in ("/../README.md", "/%2e%2e/README.md", "/..%2fREADME.md", "/..%2f..%2fCLAUDE.md",
                 "/%2e%2e/backend/app/main.py", "/assets/..%2f..%2f..%2fbackend/app/main.py"):
        body = client.get(path).text
        for secret in secrets:
            assert secret not in body, path


def test_unbuilt_frontend_gives_503_with_a_hint(client, monkeypatch, tmp_path):
    """Without dist/ the app shell is a clear 503, while the API keeps working."""
    import backend.app.main as main

    monkeypatch.setattr(main, "FRONTEND", tmp_path)
    r = client.get("/analyze")
    assert r.status_code == 503 and "npm" in r.text
    assert client.get("/api/health").status_code == 200


def test_api_cache_header_not_forced_on_api(client):
    assert client.get("/api/health").headers.get("cache-control") != "no-cache"


def test_docs_and_openapi(client):
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200


# ------------------------------------------------------------------------ ingredient keys with "/"
def test_every_ingredient_key_resolves_via_api(client):
    """INCI keys that contain '/' (69 of them) and all others must resolve when URL-encoded."""
    from urllib.parse import quote

    cat = get_catalogue()
    keys = [i.key for i in cat.ingredients.values()]
    assert any("/" in k for k in keys), "catalogue should contain slash keys"
    for key in keys:
        r = client.get(f"/api/ingredients/{quote(key, safe='')}")
        assert r.status_code == 200, key
        assert r.json()["key"] == key


def test_unknown_slash_ingredient_key_is_404_json(client):
    r = client.get("/api/ingredients/nope/not/here")
    assert r.status_code == 404 and r.json()["detail"] == "Ingredient not found"


def test_head_request_on_static_files_and_spa(client):
    from backend.app.main import FRONTEND

    if not (FRONTEND / "index.html").is_file():
        pytest.skip("frontend/dist not built")
    assert client.head("/").status_code == 200
    assert client.head("/products/abc").status_code == 200
    assert client.head("/api/nope").status_code in (404, 405)
