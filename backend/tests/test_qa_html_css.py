"""Accessibility and layout checks for the HTML shell and frontend/src/styles/app.css.

Standard library (html.parser, re) plus pytest only. Per-page checks that need the rendered
React pages (one h1, heading order, labels, alt text, button names) live in
frontend/tests/a11y.test.tsx and run with Vitest.
"""

from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
CSS_FILE = FRONTEND / "src" / "styles" / "app.css"

# The app is one HTML shell: the pages are rendered by React into <div id="root">.
PAGES = ["index.html"]

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"}
FORM_CONTROLS = {"input", "select", "textarea"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

TEXT_MIN = 4.5  # WCAG AA, normal text
UI_MIN = 3.0  # WCAG AA, large text and non-text UI (borders, icons, focus rings)

# (foreground token, background token, what it is used for)
TEXT_PAIRS = [
    ("ink", "paper", "body text on the page"),
    ("ink-2", "paper", "secondary text on the page"),
    ("ink-3", "paper", "tertiary text (.subtle) on the page"),
    ("ink", "card", "text in panels"),
    ("ink-2", "card", "secondary text in panels"),
    ("ink-3", "card", "carton labels and small print in panels"),
    ("ink", "mist", "tags"),
    ("ink", "mist-2", "hover text on buttons"),
    ("ink", "haldi-wash", "selected options and the CTA band"),
    ("ink-2", "haldi-wash", "secondary text on selected options"),
    ("ink", "haldi-mark", "highlighted flagged ingredients"),
    ("on-ink", "ink", "primary button text"),
    ("on-ink-2", "ink", "muted text on the ink band and footer"),
    ("red", "card", "avoided / error text in panels"),
    ("red", "red-wash", "alert text"),
    ("red", "paper", "warning text on the page"),
    ("green", "card", "pass text in panels"),
    ("green", "paper", "pass text on the page"),
    ("green", "green-wash", "sage tags"),
    ("amber", "amber-wash", "caution text"),
]
UI_PAIRS = [
    ("ink-3", "card", "input and option borders, checkbox marks"),
    ("ink-3", "paper", "drop-zone border"),
    ("ink", "paper", "focus ring against the page"),
    ("haldi", "ink", "icons on the ink band"),
]


# ---------- HTML helpers ----------


class PageParser(HTMLParser):
    """Collects what the checks need from one page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang: str | None = None
        self.has_charset = False
        self.has_viewport = False
        self._title_parts: list[str] = []
        self._in_title = False
        self.title = ""
        self.headings: list[tuple[int, str]] = []
        self.ids: list[str] = []
        self.imgs: list[dict] = []
        self.controls: list[tuple[str, dict, bool]] = []  # (tag, attrs, wrapped in <label>)
        self.buttons: list[tuple[dict, str]] = []
        self.links: list[tuple[dict, str]] = []
        self.refs: list[tuple[str, str]] = []  # (attribute, referenced id(s))
        self._open: list[dict] = []
        self._label_depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"] or "")
        if tag == "html":
            self.lang = a.get("lang") or ""
        elif tag == "meta":
            if "charset" in a:
                self.has_charset = True
            if (a.get("name") or "").lower() == "viewport":
                self.has_viewport = True
        elif tag == "title":
            self._in_title = True
        elif tag == "img":
            self.imgs.append(a)
        elif tag in FORM_CONTROLS and a.get("type") != "hidden":
            self.controls.append((tag, a, self._label_depth > 0))
        elif tag == "label":
            self._label_depth += 1
            if a.get("for"):
                self.refs.append(("label for", a["for"]))
        for attr in ("aria-labelledby", "aria-controls"):
            if a.get(attr):
                self.refs.append((attr, a[attr]))
        if tag in HEADING_TAGS or tag in ("a", "button"):
            self._open.append({"tag": tag, "attrs": a, "text": []})

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            self.title = "".join(self._title_parts).strip()
        elif tag == "label":
            self._label_depth = max(0, self._label_depth - 1)
        elif tag in HEADING_TAGS or tag in ("a", "button"):
            for i in range(len(self._open) - 1, -1, -1):
                if self._open[i]["tag"] == tag:
                    node = self._open.pop(i)
                    text = "".join(node["text"]).strip()
                    if tag in HEADING_TAGS:
                        self.headings.append((int(tag[1]), text))
                    elif tag == "a":
                        self.links.append((node["attrs"], text))
                    else:
                        self.buttons.append((node["attrs"], text))
                    break

    def handle_data(self, data):
        if self._in_title:
            self._title_parts.append(data)
        for node in self._open:
            node["text"].append(data)

    def label_targets(self) -> set[str]:
        return {value for kind, value in self.refs if kind == "label for"}


@lru_cache(maxsize=None)
def _page(name: str) -> PageParser:
    parser = PageParser()
    parser.feed((FRONTEND / name).read_text(encoding="utf-8"))
    parser.close()
    return parser


def _labelled(page: PageParser, attrs: dict, wrapped: bool) -> bool:
    if wrapped or (attrs.get("id") is not None and attrs["id"] in page.label_targets()):
        return True
    return bool((attrs.get("aria-label") or "").strip()) or bool(
        (attrs.get("aria-labelledby") or "").strip()
    )


# ---------- CSS helpers ----------


def _css_raw() -> str:
    return CSS_FILE.read_text(encoding="utf-8")


def _strip_comments(css: str) -> str:
    """Blank out comments but keep line breaks so line numbers stay right."""
    return re.sub(
        r"/\*.*?\*/",
        lambda m: re.sub(r"[^\n]", " ", m.group(0)),
        css,
        flags=re.S,
    )


def _css() -> str:
    return _strip_comments(_css_raw())


def _line(css: str, index: int) -> int:
    return css.count("\n", 0, index) + 1


def _media_spans(css: str) -> list[tuple[int, int]]:
    spans = []
    for m in re.finditer(r"@media[^{]*\{", css):
        depth, i = 1, m.end()
        while i < len(css) and depth:
            if css[i] == "{":
                depth += 1
            elif css[i] == "}":
                depth -= 1
            i += 1
        spans.append((m.start(), i))
    return spans


def _colour_tokens(block: str) -> dict[str, str]:
    return {name: value.strip() for name, value in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", block)}


def _root_tokens(css: str) -> dict[str, str]:
    m = re.search(r"(?<![\w.-]):root\s*\{([^{}]*)\}", css)
    assert m, "app.css has no :root block with design tokens"
    return _colour_tokens(m.group(1))


def _hex_rgb(value: str) -> tuple[int, int, int] | None:
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", value.strip())
    if not m:
        return None
    h = m.group(1)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _resolve(tokens: dict[str, str], name: str, seen: tuple = ()) -> tuple[int, int, int] | None:
    if name in seen or name not in tokens:
        return None
    m = re.fullmatch(r"var\(--([\w-]+)\)", tokens[name].strip())
    if m:
        return _resolve(tokens, m.group(1), seen + (name,))
    return _hex_rgb(tokens[name])


def _luminance(rgb: tuple[int, int, int]) -> float:
    def lin(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    lighter, darker = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _pair_ratio(tokens: dict[str, str], fg: str, bg: str) -> float:
    f, b = _resolve(tokens, fg), _resolve(tokens, bg)
    assert f is not None, f"token --{fg} is not a hex colour"
    assert b is not None, f"token --{bg} is not a hex colour"
    return contrast_ratio(f, b)


# ---------- HTML checks ----------


@pytest.mark.parametrize("page", PAGES)
def test_document_head(page):
    p = _page(page)
    assert p.lang, f"{page}: <html> has no lang attribute"
    assert p.has_charset, f"{page}: no <meta charset>"
    assert p.has_viewport, f'{page}: no <meta name="viewport">'
    assert p.title, f"{page}: <title> is empty or missing"


def test_shell_has_one_root_and_no_static_headings():
    """Headings come from the React pages (see a11y.test.tsx); the shell must not add its own."""
    p = _page("index.html")
    assert p.ids.count("root") == 1
    assert not p.headings, "the shell has static headings that would add to the page's h1"
    assert not p.imgs and not p.controls, "the shell has static images or form controls"


def test_shell_script_is_one_local_module():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script\b[^>]*>", html)
    assert len(scripts) == 1
    assert 'type="module"' in scripts[0] and 'src="/src/main.tsx"' in scripts[0]


def test_font_is_self_hosted():
    """Archivo comes from @fontsource-variable (bundled by Vite), not from Google Fonts."""
    pkg = (FRONTEND / "package.json").read_text(encoding="utf-8")
    assert "@fontsource-variable/archivo" in pkg
    assert "fonts.googleapis.com" not in (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert "Archivo Variable" in _css_raw()


@pytest.mark.parametrize("page", PAGES)
def test_images_have_alt(page):
    missing = [img.get("src", "?") for img in _page(page).imgs if "alt" not in img]
    assert not missing, f"{page}: <img> without alt: {missing}"


@pytest.mark.parametrize("page", PAGES)
def test_form_controls_have_labels(page):
    p = _page(page)
    unlabelled = [
        f"<{tag} id={a.get('id')!r} name={a.get('name')!r}>"
        for tag, a, wrapped in p.controls
        if not _labelled(p, a, wrapped)
    ]
    assert not unlabelled, f"{page}: form controls without a label: {unlabelled}"


@pytest.mark.parametrize("page", PAGES)
def test_buttons_and_links_have_accessible_text(page):
    p = _page(page)
    empty_buttons = [
        a.get("id") or a.get("class") or "<button>"
        for a, text in p.buttons
        if not ((a.get("aria-label") or "").strip() or text)
    ]
    empty_links = [
        a.get("href") or "<a>"
        for a, text in p.links
        if not ((a.get("aria-label") or "").strip() or text)
    ]
    assert not empty_buttons, f"{page}: buttons with no text: {empty_buttons}"
    assert not empty_links, f"{page}: links with no text: {empty_links}"


@pytest.mark.parametrize("page", PAGES)
def test_ids_are_unique_and_references_resolve(page):
    p = _page(page)
    counts = Counter(p.ids)
    duplicates = sorted(i for i, n in counts.items() if n > 1)
    empty = [i for i in counts if not i.strip()]
    assert not duplicates, f"{page}: duplicate ids {duplicates}"
    assert not empty, f"{page}: empty id attribute"
    dangling = []
    for attr, value in p.refs:
        for ref in value.split():
            if ref not in counts:
                dangling.append(f"{attr}={ref}")
    assert not dangling, f"{page}: references to ids that do not exist: {dangling}"


# ---------- colour contrast ----------


@pytest.mark.parametrize("fg,bg,use", TEXT_PAIRS, ids=lambda v: str(v))
def test_text_contrast(fg, bg, use):
    ratio = _pair_ratio(_root_tokens(_css()), fg, bg)
    assert ratio >= TEXT_MIN, f"--{fg} on --{bg} ({use}) is {ratio:.2f}:1, needs {TEXT_MIN}:1"


@pytest.mark.parametrize("fg,bg,use", UI_PAIRS, ids=lambda v: str(v))
def test_ui_contrast(fg, bg, use):
    ratio = _pair_ratio(_root_tokens(_css()), fg, bg)
    assert ratio >= UI_MIN, f"--{fg} on --{bg} ({use}) is {ratio:.2f}:1, needs {UI_MIN}:1"


def test_dark_theme_contrast_if_present():
    css = _css()
    dark = re.findall(r'\[data-theme="dark"\][^{]*\{([^{}]*)\}', css)
    dark += re.findall(
        r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root[^{]*\{([^{}]*)\}", css
    )
    if not dark:
        pytest.skip("app.css has no dark theme")
    tokens = _root_tokens(css)
    for block in dark:
        tokens.update(_colour_tokens(block))
    for fg, bg, use in TEXT_PAIRS:
        ratio = _pair_ratio(tokens, fg, bg)
        assert ratio >= TEXT_MIN, f"dark: --{fg} on --{bg} ({use}) is {ratio:.2f}:1"


# ---------- stylesheet structure ----------


def test_css_braces_and_parens_balance():
    css = _css()
    for open_ch, close_ch in (("{", "}"), ("(", ")")):
        depth = 0
        for i, ch in enumerate(css):
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                assert depth >= 0, f"stray '{close_ch}' at line {_line(css, i)}"
        assert depth == 0, f"unclosed '{open_ch}' in app.css ({depth} left open)"


def test_reduced_motion_rule_exists_when_motion_is_used():
    css = _css()
    if not re.search(r"(?<![\w-])(animation|transition)\s*:", css):
        pytest.skip("app.css uses no animation or transition")
    assert re.search(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)", css), (
        "animations or transitions are used but there is no prefers-reduced-motion rule"
    )


def test_focus_styles_exist():
    css = _css()
    assert ":focus-visible" in css or re.search(r":focus(?![-\w])", css), (
        "app.css has no :focus or :focus-visible style"
    )


WIDTH_RE = re.compile(r"(?<![\w-])(?:min-)?width\s*:\s*(\d+(?:\.\d+)?)px")


def test_no_fixed_width_over_360px_outside_media_queries():
    css = _css()
    spans = _media_spans(css)
    offenders = []
    for m in WIDTH_RE.finditer(css):
        if float(m.group(1)) <= 360:
            continue
        if any(start <= m.start() < end for start, end in spans):
            continue
        offenders.append(f"line {_line(css, m.start())}: {m.group(0)}")
    assert not offenders, "fixed widths over 360px outside @media (horizontal scroll risk):\n" + (
        "\n".join(offenders)
    )
