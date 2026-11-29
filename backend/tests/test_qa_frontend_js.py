"""Static QA checks for the plain-JS frontend (frontend/*.html and frontend/assets/js/*.js).

Run from the repository root:  python -m pytest -q backend/tests/test_qa_frontend_js.py
Everything is read as text and checked with regexes or small scanners; no browser, no new packages.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
JS_DIR = FRONTEND / "assets" / "js"
PAGES = sorted(FRONTEND.glob("*.html"))
JS_FILES = sorted(JS_DIR.glob("*.js"))

ALLOWED_SCRIPT_HOSTS = {"cdn.jsdelivr.net", "cdnjs.cloudflare.com", "unpkg.com"}
EXACT_VERSION = r"\d+\.\d+\.\d+"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


# ----------------------------------------------------------------------------- JS scanning
def _skip_string(src: str, i: int) -> int:
    quote = src[i]
    j = i + 1
    while j < len(src):
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == quote:
            return j + 1
        j += 1
    return j


def _skip_template(src: str, i: int) -> int:
    j = i + 1
    while j < len(src):
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == "`":
            return j + 1
        if src.startswith("${", j):
            j = _expr_end(src, j + 2) + 1
            continue
        j += 1
    return j


def _expr_end(src: str, i: int) -> int:
    """Index of the '}' that closes a ${...} expression whose body starts at i."""
    depth = 0
    j = i
    while j < len(src):
        c = src[j]
        if c in "\"'":
            j = _skip_string(src, j)
            continue
        if c == "`":
            j = _skip_template(src, j)
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            if depth == 0:
                return j
            depth -= 1
        j += 1
    return j


def _statement_end(src: str, i: int) -> int:
    depth = 0
    j = i
    while j < len(src):
        c = src[j]
        if c in "\"'":
            j = _skip_string(src, j)
            continue
        if c == "`":
            j = _skip_template(src, j)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return j
            depth -= 1
        elif c == ";" and depth == 0:
            return j
        j += 1
    return j


def _template_exprs(text: str, base: int = 0) -> list[tuple[int, str]]:
    """(offset, body) for every ${...} in text, nested ones included."""
    out: list[tuple[int, str]] = []
    i = 0
    while i < len(text):
        if text.startswith("${", i):
            end = _expr_end(text, i + 2)
            body = text[i + 2:end]
            out.append((base + i, body))
            out.extend(_template_exprs(body, base + i + 2))
            i = end + 1
        else:
            i += 1
    return out


def js_exports(src: str) -> set[str]:
    names = set(re.findall(
        r"export\s+(?:async\s+)?(?:const|let|var|function\*?|class)\s+([\w$]+)", src))
    for block in re.findall(r"export\s*\{([^}]*)\}", src):
        for part in block.split(","):
            part = part.strip()
            if part:
                names.add(part.split(" as ")[-1].strip())
    if re.search(r"export\s+default\b", src):
        names.add("default")
    return names


IMPORT_RE = re.compile(r"import\s*\{([^}]*)\}\s*from\s*[\"']([^\"']+)[\"']")
SIDE_IMPORT_RE = re.compile(r"import\s*[\"']([^\"']+)[\"']")


def js_imports(src: str) -> list[tuple[str, str]]:
    """(name, specifier) pairs for named imports; the name is the exported name."""
    out = []
    for block, spec in IMPORT_RE.findall(src):
        for part in block.split(","):
            part = part.strip()
            if part:
                out.append((part.split(" as ")[0].strip(), spec))
    return out


def module_specs(src: str) -> list[str]:
    specs = [spec for _, spec in IMPORT_RE.findall(src)]
    specs += SIDE_IMPORT_RE.findall(src)
    specs += re.findall(r"import\(\s*[\"']([^\"']+)[\"']\s*\)", src)
    specs += re.findall(r"\bfrom\s*[\"']([^\"']+)[\"']", src)
    return specs


# ----------------------------------------------------------------------------- id lookups
LOOKUP_RE = re.compile(
    r"""(?:\$\$?|querySelectorAll|querySelector|getElementById)\(\s*(["'`])(.*?)\1""", re.S)
ID_IN_SELECTOR = re.compile(r"(?:^|[\s,>+~(])#([A-Za-z][\w-]*)")


def js_id_lookups(src: str) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """Return (static ids looked up, dynamic ids) as (id-or-template, line) pairs."""
    static, dynamic = [], []
    for m in LOOKUP_RE.finditer(src):
        sel = m.group(2)
        if m.group(1) == "`" and "${" in sel:
            if re.search(r"#\$\{", sel):
                dynamic.append((sel, line_of(src, m.start())))
            continue
        if m.group(0).startswith("getElementById"):
            static.append((sel, line_of(src, m.start())))
            continue
        for found in ID_IN_SELECTOR.findall(sel):
            static.append((found, line_of(src, m.start())))
    return static, dynamic


def expand_dynamic_ids(src: str, template: str, line: int) -> list[str]:
    """Resolve "#${prefix}-suffix" by finding the function that takes `prefix` and the
    string literals it is called with in this file (e.g. picker("avoid"))."""
    m = re.search(r"#\$\{(\w+)\}-([\w-]+)", template)
    if not m:
        return []
    var, suffix = m.group(1), m.group(2)
    decl = list(re.finditer(r"function\s+(\w+)\(\s*" + var + r"\b", src))
    if not decl:
        return []
    name = decl[-1].group(1)
    return [f"{arg}-{suffix}" for arg in re.findall(
        r"\b" + name + r"\(\s*[\"']([\w-]+)[\"']", src)]


def js_created_ids(src: str) -> set[str]:
    return set(re.findall(r"""\bid=\\?["']([\w-]+)\\?["']""", src))


def html_ids(html: str) -> set[str]:
    return set(re.findall(r"""\sid\s*=\s*["']([^"']+)["']""", html))


# ----------------------------------------------------------------------------- innerHTML
INNER_RE = re.compile(r"\.innerHTML\s*\+?=")
SAFE_CALL = re.compile(
    r"^(esc|num|money|icon|priceHTML|productCard|productVisual|familyTag|shopLinks|stars|"
    r"skeletonCards|errorState|meter|encodeURIComponent|sized|pct|summaryTags|resultCard|"
    r"aiCard|aiResultsLine|radio|opt|renderGuides|Math\.\w+)\(")
SAFE_TABLE = re.compile(
    r"^(CONCERN_ICON|CONCERN_SHORT|FAMILY_SHORT|LIST_QUALITY|COMEDO|FLAG_NOTE|TINTS|PACKS|"
    r"CATEGORY_SHAPE|TILE_TINTS|PART|SKIN|SKIN_LABELS|PRESETS|STEPS|FUNNEL)\b")


def _call_end(src: str, open_at: int) -> int:
    """Index of the ')' that closes the call whose '(' is at open_at."""
    depth, j = 0, open_at
    while j < len(src):
        c = src[j]
        if c in "\"'":
            j = _skip_string(src, j)
            continue
        if c == "`":
            j = _skip_template(src, j)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return j


def innerhtml_expressions(src: str) -> list[tuple[int, str]]:
    """(line, expression) for every ${...} inside a value assigned to .innerHTML."""
    found = []
    for m in INNER_RE.finditer(src):
        start = m.end()
        rhs = src[start:_statement_end(src, start)]
        for offset, body in _template_exprs(rhs, start):
            found.append((line_of(src, offset), body.strip()))
    return found


NUMERIC_FIELDS = {"ingredient_count", "unmatched_count", "comedogenic", "product_count",
                  "total", "eligible", "excluded", "strength", "length", "score", "price",
                  "mrp", "discount_pct", "similarity"}
STRING_LITERAL = re.compile(r"""^(["'`]).*\1$""", re.S)


def _split_top_level(expr: str, seps: tuple[str, ...]) -> list[str]:
    """Split expr at separators outside brackets, strings and templates."""
    parts, buf, depth, i = [], [], 0, 0
    while i < len(expr):
        c = expr[i]
        if c in "\"'":
            j = _skip_string(expr, i)
        elif c == "`":
            j = _skip_template(expr, i)
        else:
            j = i + 1
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif depth == 0:
                sep = next((x for x in seps if expr.startswith(x, i)), None)
                if sep and not expr.startswith("?.", i):
                    parts.append("".join(buf).strip())
                    buf = []
                    i += len(sep)
                    continue
        buf.append(expr[i:j])
        i = j
    parts.append("".join(buf).strip())
    return parts


def _value_parts(expr: str) -> list[str]:
    """Parts of a ternary or logical expression that can become rendered text.
    A top-level ternary's condition is dropped; logical operands are all values."""
    if len(_split_top_level(expr, ("?",))) > 1:
        rest = _after_first_top_level(expr, "?")
        return _split_top_level(rest, ("?", ":", "||", "&&"))
    return _split_top_level(expr, ("||", "&&"))


def _after_first_top_level(expr: str, sep: str) -> str:
    parts = _split_top_level(expr, (sep,))
    return sep.join(parts[1:])


def _part_is_safe(part: str) -> bool:
    if not part or STRING_LITERAL.match(part) or re.fullmatch(r"[\d.]+", part):
        return True
    if SAFE_CALL.match(part) or SAFE_TABLE.match(part) or "=>" in part:
        return True  # a helper that escapes, a constant table, or a .map() container
    if ".map(familyTag)" in part:
        return True
    if re.fullmatch(r"[\w\s.*/()+\-%\[\]]+", part) and re.search(r"[*/]", part):
        return True  # arithmetic on numbers, e.g. "v * 100"
    fields = re.findall(r"\.(\w+)", part)
    if fields and all(f in NUMERIC_FIELDS for f in fields) and not re.search(r"\w\(", part):
        return True
    # Property reads or unknown calls on values are what could carry API text.
    return not (re.search(r"(?<![\w)\]])\w+\.\w", part) or re.search(r"\w\(", part))


def is_safe_expression(expr: str) -> bool:
    return all(_part_is_safe(p) for p in _value_parts(expr))


# Expressions reviewed by hand: they are interpolated into innerHTML but cannot carry
# API text (numbers, constants, or values already passed through esc() one level up).
# Key is "<file name>::<expression text>"; keep the reason next to each entry.
REVIEWED_SAFE: dict[str, str] = {
    "analyze.js::l.toLowerCase()": "funnel label from the static FUNNEL table, not API text",
    "ui.js::new Date().getFullYear()": "the current year, a number",
}


# ----------------------------------------------------------------------------- routes
@pytest.fixture(scope="module")
def api_routes():
    from backend.app.main import app

    routes = []
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path or ":path" in path:  # the /api/{rest:path} catch-all matches everything
            continue
        parts = re.split(r"(\{[^}]+\})", path)
        pattern = "".join("[^/]+" if p.startswith("{") else re.escape(p) for p in parts)
        routes.append((re.compile(pattern + "$"), set(getattr(route, "methods", None) or [])))
    return routes


def api_path_from_js(raw: str) -> str:
    raw = raw.replace("${qs(o)}", "")
    raw = re.sub(r"\$\{[^}]*\}", "X", raw)
    return raw.split("?")[0]


# ============================================================================= tests
@pytest.mark.parametrize("js", JS_FILES, ids=lambda p: p.name)
def test_relative_imports_resolve_and_names_are_exported(js):
    src = read(js)
    problems = []
    for spec in module_specs(src):
        if spec.startswith("http"):
            continue
        if not spec.startswith("."):
            problems.append(f"bare specifier {spec!r}")
            continue
        target = (js.parent / spec).resolve()
        if not target.is_file():
            problems.append(f"missing module {spec!r}")
    for name, spec in js_imports(src):
        target = (js.parent / spec).resolve()
        if target.is_file() and name not in js_exports(read(target)):
            problems.append(f"{name!r} is not exported by {spec!r}")
    assert not problems, f"{rel(js)}: " + "; ".join(problems)


def module_graph_pages() -> dict[Path, set[Path]]:
    """Map each JS module to the HTML pages that load it, directly or through imports."""
    graph: dict[Path, set[Path]] = {}
    for page in PAGES:
        queue = []
        for tag in re.findall(r"<script\b[^>]*>", read(page)):
            if 'type="module"' not in tag:
                continue
            src_m = re.search(r"""src\s*=\s*["']([^"']+)["']""", tag)
            if src_m and not src_m.group(1).startswith("http"):
                queue.append((page.parent / src_m.group(1)).resolve())
        seen = set()
        while queue:
            mod = queue.pop()
            if mod in seen or not mod.is_file():
                continue
            seen.add(mod)
            graph.setdefault(mod, set()).add(page)
            for spec in module_specs(read(mod)):
                if spec.startswith("."):
                    queue.append((mod.parent / spec).resolve())
    return graph


@pytest.mark.parametrize("js", JS_FILES, ids=lambda p: p.name)
def test_every_id_the_js_looks_up_exists_on_its_pages(js):
    graph = module_graph_pages()
    src = read(js)
    pages = graph.get(js.resolve(), set())
    static, dynamic = js_id_lookups(src)
    problems = []
    for tpl, line in dynamic:
        resolved = expand_dynamic_ids(src, tpl, line)
        if not resolved:
            problems.append(f"line {line}: cannot resolve dynamic id {tpl!r}")
        static.extend((rid, line) for rid in resolved)
    created = js_created_ids(src)
    for ident, line in static:
        if ident in created:
            continue
        for page in pages:
            if ident not in html_ids(read(page)):
                problems.append(f"{rel(js)}:{line} '#{ident}' missing in {page.name}")
    if not pages:
        pytest.skip(f"{js.name} is not loaded by any page")
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_scripts_and_local_references_exist(page):
    html = read(page)
    problems = []
    for tag in re.findall(r"<(?:script|link|img|a|source|iframe)\b[^>]*>", html):
        for attr, value in re.findall(r"""\b(src|href)\s*=\s*["']([^"']+)["']""", tag):
            if value.startswith(("http://", "https://", "//", "mailto:", "tel:", "data:", "#")):
                continue
            if value.startswith("/api/"):
                continue  # served by FastAPI, not by the static folder
            path_part = urlsplit(value).path
            if not path_part:
                continue
            base = FRONTEND if path_part.startswith("/") else page.parent
            if not (base / path_part.lstrip("/")).exists():
                problems.append(f"{attr}={value!r}")
    assert not problems, f"{page.name}: missing local targets {problems}"


@pytest.mark.parametrize("js", JS_FILES, ids=lambda p: p.name)
def test_js_links_to_local_pages_exist(js):
    missing = [m for m in re.findall(r"[\"'`]([\w-]+\.html)", read(js))
               if not (FRONTEND / m).is_file()]
    assert not missing, f"{rel(js)} links to missing pages {missing}"


def _pinned(url: str) -> bool:
    parts = urlsplit(url)
    host, path = parts.hostname or "", parts.path
    if host == "cdnjs.cloudflare.com":
        return re.search(r"^/ajax/libs/[^/]+/" + EXACT_VERSION + "/", path) is not None
    return re.search(r"@" + EXACT_VERSION + r"(/|$)", path) is not None


def _resolve_constants(src: str, url: str) -> str:
    """Replace ${NAME} in a URL with the string value of `const NAME = "..."` in the same file."""
    def sub(m):
        value = re.search(r"const\s+" + m.group(1) + r"\s*=\s*[\"']([^\"']+)[\"']", src)
        return value.group(1) if value else m.group(0)
    return re.sub(r"\$\{(\w+)\}", sub, url)


def external_script_urls() -> list[tuple[str, str]]:
    found = []
    for page in PAGES:
        for tag in re.findall(r"<script\b[^>]*>", read(page)):
            m = re.search(r"""src\s*=\s*["'](https?://[^"']+)["']""", tag)
            if m:
                found.append((rel(page), m.group(1)))
    for js in JS_FILES:
        src = read(js)
        for spec in module_specs(src):
            if spec.startswith("http"):
                found.append((rel(js), _resolve_constants(src, spec)))
        for url in re.findall(r"https?://[^\s\"'`)]+", src):
            if re.search(r"/npm/|/ajax/libs/|\.m?js(\?|$)|\.wasm(\?|$)", url):
                found.append((rel(js), _resolve_constants(src, url)))
    return found


def test_external_scripts_come_from_allowed_cdns_at_exact_versions():
    problems = []
    for where, url in external_script_urls():
        host = urlsplit(url).hostname or ""
        if host not in ALLOWED_SCRIPT_HOSTS:
            problems.append(f"{where}: {host} not allowed ({url})")
        elif not _pinned(url):
            problems.append(f"{where}: version not pinned to x.y.z ({url})")
    assert not problems, "\n".join(problems)


def test_stylesheets_come_only_from_google_fonts():
    for page in PAGES:
        for tag in re.findall(r"<link\b[^>]*>", read(page)):
            if "stylesheet" not in tag:
                continue
            for url in re.findall(r"""href\s*=\s*["'](https?://[^"']+)["']""", tag):
                assert urlsplit(url).hostname == "fonts.googleapis.com", f"{page.name}: {url}"


@pytest.mark.parametrize("js", JS_FILES, ids=lambda p: p.name)
def test_innerhtml_api_text_is_escaped(js):
    src = read(js)
    flagged = []
    for line, expr in innerhtml_expressions(src):
        key = f"{js.name}::{expr}"
        if key in REVIEWED_SAFE or is_safe_expression(expr):
            continue
        flagged.append(f"{rel(js)}:{line} ${{{expr}}}")
    assert not flagged, "unescaped values in innerHTML (wrap in esc()):\n" + "\n".join(flagged)


def test_api_paths_used_by_js_exist_as_routes(api_routes):
    calls = []
    for js in JS_FILES:
        src = read(js)
        for m in re.finditer(r"""\brequest\(\s*(["'`])(.*?)\1""", src, re.S):
            window = src[m.start():_call_end(src, m.start() + len("request"))]
            calls.append((rel(js), line_of(src, m.start()), "/api" + api_path_from_js(m.group(2)),
                          "POST" in window))
        for m in re.finditer(r"""["'`](/api/[^"'`\s]*)""", src):
            calls.append((rel(js), line_of(src, m.start()), api_path_from_js(m.group(1)), False))
    assert calls, "expected the JS to call the API"
    problems = []
    for where, line, path, is_post in calls:
        wanted = "POST" if is_post else "GET"
        matches = [methods for rx, methods in api_routes if rx.match(path)]
        if not matches:
            problems.append(f"{where}:{line} {path} has no route")
        elif not any(wanted in methods for methods in matches):
            problems.append(f"{where}:{line} {path} has no {wanted} route")
    assert not problems, "\n".join(problems)


def test_static_label_tables_cover_every_concern_and_family():
    from backend.app.catalogue import get_catalogue

    cat = get_catalogue()
    ui = read(JS_DIR / "ui.js")

    def keys_of(name: str) -> set[str]:
        body = re.search(r"export const " + name + r"\s*=\s*\{(.*?)\};", ui, re.S).group(1)
        return set(re.findall(r"(\w+)\s*:", body))

    concerns = set(cat.concerns)
    families = set(cat.families)
    assert concerns <= keys_of("CONCERN_SHORT"), concerns - keys_of("CONCERN_SHORT")
    assert concerns <= keys_of("CONCERN_ICON"), concerns - keys_of("CONCERN_ICON")
    assert families <= keys_of("FAMILY_SHORT"), families - keys_of("FAMILY_SHORT")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("js", JS_FILES, ids=lambda p: p.name)
def test_node_parses_every_module(js, tmp_path):
    # Copy to .mjs so node parses ES module syntax (imports, top-level await) with no package.json.
    target = tmp_path / (js.stem + ".mjs")
    target.write_text(read(js), encoding="utf-8")
    result = subprocess.run(["node", "--check", str(target)], capture_output=True, text=True,
                            timeout=60)
    assert result.returncode == 0, result.stderr
