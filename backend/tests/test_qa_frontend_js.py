"""Static QA checks for the React app source (frontend/src/**/*.ts, *.tsx, frontend/index.html).

Run from the repository root:  python -m pytest -q backend/tests/test_qa_frontend_js.py
Everything is read as text and checked with regexes; no browser, no node. The type checker
(`npm run typecheck`), ESLint and Vitest cover the rest from the frontend side.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from conftest import FRONTEND, ROOT, SRC, src_files

FILES = src_files()
INDEX_HTML = FRONTEND / "index.html"

FORBIDDEN_HOSTS = ("cdn.jsdelivr.net", "cdnjs.cloudflare.com", "unpkg.com", "fonts.googleapis.com",
                   "fonts.gstatic.com", "esm.sh", "cdn.skypack.dev", "huggingface.co",
                   "googleapis.com")
EXTENSIONS = (".ts", ".tsx", ".css", ".json")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def strip_comments(src: str) -> str:
    """Blank out // and /* */ comments but keep line numbers (URLs inside strings stay)."""
    src = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), src, flags=re.S)
    return re.sub(r"(?m)(^|[^:\"'`\\])//[^\n]*", lambda m: m.group(1), src)


# ----------------------------------------------------------------------------- modules
SPEC_RES = (
    re.compile(r"""\bfrom\s*["']([^"']+)["']"""),
    re.compile(r"""\bimport\s*["']([^"']+)["']"""),
    re.compile(r"""\bimport\(\s*["']([^"']+)["']\s*\)"""),
)


def module_specs(src: str) -> list[str]:
    return [m for rx in SPEC_RES for m in rx.findall(src)]


def resolve_module(base: Path, spec: str) -> Path | None:
    target = (base.parent / spec).resolve()
    if target.is_file():
        return target
    for ext in EXTENSIONS:
        if target.with_name(target.name + ext).is_file():
            return target.with_name(target.name + ext)
        if (target / f"index{ext}").is_file():
            return target / f"index{ext}"
    return None


def ts_exports(src: str) -> set[str]:
    names = set(re.findall(
        r"export\s+(?:declare\s+)?(?:async\s+)?(?:const|let|var|function\*?|class|interface|type|enum)"
        r"\s+([\w$]+)", src))
    for block in re.findall(r"export\s*(?:type\s*)?\{([^}]*)\}", src):
        for part in block.split(","):
            if part.strip():
                names.add(part.split(" as ")[-1].strip())
    if re.search(r"export\s+default\b", src):
        names.add("default")
    return names


def named_imports(src: str) -> list[tuple[str, str]]:
    out = []
    pattern = r"""import\s+(?:type\s+)?(?:[\w$]+\s*,\s*)?\{([^}]*)\}\s*from\s*["']([^"']+)["']"""
    for m in re.finditer(pattern, src):
        for part in m.group(1).split(","):
            name = re.sub(r"^type\s+", "", part.strip()).split(" as ")[0].strip()
            if name:
                out.append((name, m.group(2)))
    return out


def ids(p: Path) -> str:
    return p.relative_to(SRC).as_posix()


@pytest.mark.parametrize("path", FILES, ids=ids)
def test_relative_imports_resolve_and_names_are_exported(path):
    src = strip_comments(read(path))
    problems = []
    for spec in module_specs(src):
        if spec.startswith("."):
            if resolve_module(path, spec) is None:
                problems.append(f"missing module {spec!r}")
        elif urlsplit(spec).scheme in ("http", "https"):
            problems.append(f"remote module {spec!r}")
    for name, spec in named_imports(src):
        target = resolve_module(path, spec) if spec.startswith(".") else None
        if target and target.suffix in (".ts", ".tsx") and name not in ts_exports(read(target)):
            problems.append(f"{name!r} is not exported by {spec!r}")
    assert not problems, f"{rel(path)}: " + "; ".join(problems)


def test_every_expected_source_file_exists():
    names = {p.relative_to(SRC).as_posix() for p in FILES}
    for needed in ("main.tsx", "App.tsx", "api/client.ts", "ai/skinModel.ts", "ai/imageCheck.ts",
                   "lib/labels.ts", "pages/Home.tsx", "pages/Analyze.tsx", "pages/Products.tsx",
                   "pages/Product.tsx", "pages/Ingredients.tsx", "pages/Ingredient.tsx"):
        assert needed in names, needed


# ----------------------------------------------------------------------------- third parties
@pytest.mark.parametrize("path", FILES, ids=ids)
def test_no_cdn_or_remote_urls_in_src(path):
    """Everything ships from our own origin: no CDN, no remote module, no remote model host."""
    code = strip_comments(read(path))
    urls = re.findall(r"https?://[^\s\"'`)<>]+", code)
    bad = [u for u in urls if any(h in u for h in FORBIDDEN_HOSTS)]
    assert not bad, f"{rel(path)}: {bad}"
    # w3.org is only an XML namespace string (never fetched); any other absolute URL needs review.
    other = [u for u in urls if urlsplit(u).hostname != "www.w3.org"]
    assert not other, f"{rel(path)}: unexpected absolute URLs {other}"


def test_index_html_loads_only_local_resources():
    html = read(INDEX_HTML)
    for tag in re.findall(r"<(?:script|link)\b[^>]*>", html):
        for url in re.findall(r"""\b(?:src|href)\s*=\s*["']([^"']+)["']""", tag):
            if url.startswith("data:"):
                continue
            assert not url.startswith(("http://", "https://", "//")), f"remote resource {url}"
    assert not re.search(r"@import|url\(\s*[\"']?https?:", html)


def test_stylesheet_has_no_remote_urls():
    css = read(SRC / "styles" / "app.css")
    assert not re.search(r"@import\s+(url\()?[\"']?https?:", css)
    assert not re.search(r"url\(\s*[\"']?(https?:)?//", css), "remote url() in app.css"


# ----------------------------------------------------------------------------- unsafe sinks
SINKS = [
    ("dangerouslySetInnerHTML", r"dangerouslySetInnerHTML"),
    ("innerHTML", r"\.innerHTML\b"),
    ("outerHTML", r"\.outerHTML\b"),
    ("insertAdjacentHTML", r"insertAdjacentHTML"),
    ("document.write", r"document\.write(ln)?\s*\("),
    ("eval", r"(?<![\w.$])eval\s*\("),
    ("new Function", r"new\s+Function\s*\("),
    ("string timers", r"set(Timeout|Interval)\s*\(\s*[\"'`]"),
    ("javascript: URL", r"javascript:"),
    ("trust_remote_code", r"trust_remote_code"),
]


@pytest.mark.parametrize("path", FILES, ids=ids)
def test_no_unsafe_html_or_code_sinks(path):
    code = strip_comments(read(path))
    hits = [name for name, rx in SINKS if re.search(rx, code)]
    assert not hits, f"{rel(path)} uses {hits}"


@pytest.mark.parametrize("path", FILES, ids=ids)
def test_external_links_use_noopener(path):
    code = strip_comments(read(path))
    for m in re.finditer(r"target=\"_blank\"", code):
        window = code[max(0, m.start() - 200):m.end() + 200]
        where = f"{rel(path)}:{line_of(code, m.start())}"
        assert "noopener" in window, f"{where} target=_blank without rel=noopener"


def test_urls_from_the_api_go_through_safe_url():
    """Links and images that come from API data are https-only via lib/safeUrl.ts."""
    safe = read(SRC / "lib" / "safeUrl.ts")
    assert 'startsWith("https://")' in safe
    for name in ("ShopLinks.tsx", "ProductVisual.tsx"):
        assert "safeUrl" in read(SRC / "components" / name), name


def test_no_inline_script_or_handlers_in_index_html():
    html = read(INDEX_HTML)
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S):
        assert re.search(r"\bsrc\s*=", m.group(1)), "inline <script> in index.html"
        assert not m.group(2).strip(), "script tag with a body"
    assert not re.search(r"<[^>]+\son[a-z]+\s*=", html), "inline event handler in index.html"


@pytest.mark.parametrize("path", FILES, ids=ids)
def test_no_inline_event_attribute_strings_in_src(path):
    """React uses onClick={...} props; a raw on...= attribute in a string is an HTML handler."""
    code = strip_comments(read(path))
    assert not re.search(r"""["'`][^"'`\n]*<[a-z]+[^>\n]*\son[a-z]+\s*=""", code), rel(path)


# ----------------------------------------------------------------------------- API use
@pytest.fixture(scope="module")
def api_routes():
    from backend.app.main import app

    routes = []
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path or path in ("/{path:path}", "/api/{rest:path}"):  # catch-alls match everything
            continue
        parts = re.split(r"(\{[^}]+\})", path)
        def part(p):  # {key:path} params may contain "/"
            if p.startswith("{"):
                return ".+" if ":path}" in p else "[^/]+"
            return re.escape(p)

        pattern = "".join(part(p) for p in parts)
        routes.append((re.compile(pattern + "$"), set(getattr(route, "methods", None) or [])))
    return routes


def test_api_paths_used_by_the_client_exist_as_routes(api_routes):
    src = read(SRC / "api" / "client.ts")
    calls = []
    for m in re.finditer(r"""\brequest<[^>]*>\(\s*(["'`])(.*?)\1(?=([^\n]*\n[^\n]*))""", src, re.S):
        raw = m.group(2).replace("${qs(o)}", "")
        path = "/api" + re.sub(r"\$\{[^}]*\}", "X", raw).split("?")[0]
        calls.append((line_of(src, m.start()), path, "POST" in m.group(3)[:200]))
    assert len(calls) >= 6, "expected the client to call the API"
    problems = []
    for line, path, is_post in calls:
        wanted = "POST" if is_post else "GET"
        matches = [methods for rx, methods in api_routes if rx.match(path)]
        if not matches:
            problems.append(f"client.ts:{line} {path} has no route")
        elif not any(wanted in methods for methods in matches):
            problems.append(f"client.ts:{line} {path} has no {wanted} route")
    assert not problems, "\n".join(problems)


def test_only_the_api_client_uses_fetch():
    for path in FILES:
        if path.name == "client.ts":
            continue
        assert not re.search(r"(?<![\w.])fetch\s*\(", strip_comments(read(path))), rel(path)


def test_absolute_api_paths_in_src_exist():
    """Every /api/... path written in the source (links like /api/docs too) is a server path."""
    from backend.app.main import app

    known = {getattr(r, "path", "") for r in app.routes}
    for path in FILES:
        for m in re.finditer(r"""["'`](/api/[a-z]+)""", strip_comments(read(path))):
            assert any(k.startswith(m.group(1)) for k in known), f"{rel(path)}: {m.group(1)}"


def test_static_label_tables_cover_every_concern_and_family():
    from backend.app.catalogue import get_catalogue

    cat = get_catalogue()
    labels = read(SRC / "lib" / "labels.ts")

    def keys_of(name: str) -> set[str]:
        body = re.search(r"export const " + name + r"[^=]*=\s*\{(.*?)\n\};", labels, re.S).group(1)
        return set(re.findall(r"(\w+)\s*:\s*[\"']", body))

    concerns, families = set(cat.concerns), set(cat.families)
    assert concerns <= keys_of("CONCERN_SHORT"), concerns - keys_of("CONCERN_SHORT")
    assert concerns <= keys_of("CONCERN_ICON"), concerns - keys_of("CONCERN_ICON")
    assert families <= keys_of("FAMILY_SHORT"), families - keys_of("FAMILY_SHORT")


def test_every_route_in_app_has_a_page():
    app = read(SRC / "App.tsx")
    for route in ("index element={<Home />}", 'path="analyze"', 'path="products"',
                  'path="products/:id"', 'path="ingredients"', 'path="ingredients/:key"',
                  'path="*"'):
        assert route in app, route
    # old .html URLs keep working through client-side redirects
    for old in ("index.html", "analyze.html", "products.html", "product.html", "ingredients.html",
                "ingredient.html"):
        assert f'path="{old}"' in app, old
