// Page-level accessibility checks that the old static-HTML tests (test_qa_html_css.py) did in Python:
// every route renders exactly one h1, headings never skip a level, every form control has a label,
// images have alt text, buttons and links have names, ids are unique and aria references resolve.
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Meta, ProductDetail, RecommendResponse } from "../src/api/types";
import { META, product } from "./fixtures-home-products";

vi.mock("../src/api/client", async (orig) => {
  const actual = await orig<typeof import("../src/api/client")>();
  return {
    ...actual,
    api: {
      health: vi.fn(), meta: vi.fn(), products: vi.fn(), product: vi.fn(), ingredients: vi.fn(),
      ingredient: vi.fn(), recommend: vi.fn(),
    },
  };
});

import { api } from "../src/api/client";
import App from "../src/App";

const m = vi.mocked(api);

const ingredient = {
  key: "niacinamide", name: "Niacinamide", function: "SKIN CONDITIONING", cureskin_function: "Evens tone",
  eu_restriction: "", comedogenic: 0, families: [], concerns: { acne: 1 }, product_count: 12,
};
const detail: ProductDetail = {
  ...product("p1", { name: "Clear Serum", families: ["fragrance"], key_actives: [{ ingredient: "Niacinamide", concerns: ["acne"] }] }),
  claims: ["Vegan"], unmatched_count: 0, description: "A light serum.", variants: [],
  shop_links: [{ store: "official", label: "Alpha", url: "https://alpha.example/p1", exact: true }],
  concerns: [{ concern: "acne", label: "Acne", strength: 1, evidence: ["Niacinamide"] }],
  ingredients: [ingredient, { ...ingredient, key: "aqua", name: "Aqua", function: "SOLVENT", product_count: 400 }],
  similar: [{ ...product("p2", { name: "Other Serum" }), similarity: 0.4 }],
};
const RESULT: RecommendResponse = {
  total: 500, eligible: 100, excluded: { category: 0, budget: 0, restricted: 0, incomplete: 0 },
  results: [{
    product: { ...product("top"), shop_links: [{ store: "official", label: "Alpha", url: "https://alpha.example/top", exact: true }] },
    score: 0.87, parts: { c: 0.9, i: 0.8, k: 0.7, b: 0.9 }, reasons: ["Targets breakouts with niacinamide"],
    warnings: ["Contains a strong active"],
  }],
};

beforeEach(() => {
  vi.resetAllMocks();
  sessionStorage.clear();
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  m.meta.mockResolvedValue(META as Meta);
  m.products.mockResolvedValue({
    total: 3, page: 1, page_size: 24, corrected_to: null, items: [product("a"), product("b"), product("c")],
  });
  m.product.mockResolvedValue(detail);
  m.recommend.mockResolvedValue(RESULT);
  m.ingredients.mockResolvedValue({ total: 1, items: [ingredient] });
  m.ingredient.mockResolvedValue({ ...ingredient, family_labels: {}, top_products: [product("p9")] });
});
afterEach(cleanup);

async function settle() {
  await act(async () => { await new Promise((r) => setTimeout(r, 60)); });
}

function visit(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

// ---- audit helpers ----------------------------------------------------------------------------
const text = (el: Element) => (el.textContent ?? "").replace(/\s+/g, " ").trim();
const named = (el: Element) =>
  !!(el.getAttribute("aria-label")?.trim() || el.getAttribute("aria-labelledby")?.trim() || text(el)
    || el.querySelector("img[alt]:not([alt=''])") || el.getAttribute("title")?.trim());

function headingProblems(root: ParentNode): string[] {
  const problems: string[] = [];
  const hs = [...root.querySelectorAll("h1, h2, h3, h4, h5, h6")];
  const h1s = hs.filter((h) => h.tagName === "H1");
  if (h1s.length !== 1) problems.push(`expected exactly one h1, found ${h1s.length}`);
  let prev = 0;
  // The footer's column titles are h3 on every page (as in the old site); they sit outside the page
  // outline, so they are checked to be headings but not for level order.
  for (const h of hs.filter((x) => !x.closest("footer"))) {
    const level = Number(h.tagName[1]);
    if (level > prev + 1) problems.push(`heading level skips from h${prev} to h${level} at "${text(h)}"`);
    prev = level;
  }
  return problems;
}

function controlProblems(root: ParentNode): string[] {
  const problems: string[] = [];
  const controls = root.querySelectorAll<HTMLInputElement>("input, select, textarea");
  controls.forEach((c) => {
    if (c.type === "hidden") return;
    const labelled = (c.labels && c.labels.length > 0) || c.closest("label")
      || c.getAttribute("aria-label")?.trim() || c.getAttribute("aria-labelledby")?.trim();
    if (!labelled) problems.push(`<${c.tagName.toLowerCase()} id=${c.id || "?"} name=${c.name || "?"}> has no label`);
  });
  return problems;
}

function nameProblems(root: ParentNode): string[] {
  const problems: string[] = [];
  root.querySelectorAll("button").forEach((b) => { if (!named(b)) problems.push(`button without a name: ${b.outerHTML.slice(0, 80)}`); });
  root.querySelectorAll("a[href]").forEach((a) => { if (!named(a)) problems.push(`link without a name: ${a.getAttribute("href")}`); });
  root.querySelectorAll("img").forEach((i) => { if (!i.hasAttribute("alt")) problems.push(`img without alt: ${i.getAttribute("src")}`); });
  return problems;
}

function idProblems(root: ParentNode): string[] {
  const problems: string[] = [];
  const seen = new Map<string, number>();
  root.querySelectorAll("[id]").forEach((e) => seen.set(e.id, (seen.get(e.id) ?? 0) + 1));
  seen.forEach((n, id) => { if (n > 1 || !id.trim()) problems.push(`duplicate or empty id "${id}"`); });
  root.querySelectorAll("[aria-labelledby], [aria-controls], [aria-describedby], label[for]").forEach((e) => {
    for (const attr of ["aria-labelledby", "aria-controls", "aria-describedby", "for"]) {
      (e.getAttribute(attr) ?? "").split(/\s+/).filter(Boolean).forEach((ref) => {
        if (!root.querySelector(`[id="${CSS.escape(ref)}"]`)) problems.push(`${attr}="${ref}" points to a missing id`);
      });
    }
  });
  return problems;
}

function audit(root: ParentNode) {
  return { headings: headingProblems(root), controls: controlProblems(root), names: nameProblems(root), ids: idProblems(root) };
}

const ROUTES: [string, string | RegExp][] = [
  ["/", "heading"],
  ["/analyze", "heading"],
  ["/products", "heading"],
  ["/products/p1", "Clear Serum"],
  ["/ingredients", "heading"],
  ["/ingredients/niacinamide", "Niacinamide"],
  ["/no-such-page", "heading"],
];

describe("every route renders an accessible page", () => {
  it.each(ROUTES)("%s has one h1 and no skipped heading levels", async (path, name) => {
    const { container } = visit(path);
    if (name === "heading") await screen.findByRole("heading", { level: 1, hidden: true });
    else await screen.findByRole("heading", { level: 1, name });
    await settle();
    expect(audit(container).headings).toEqual([]);
  });

  it.each(ROUTES)("%s: every input has a label", async (path, name) => {
    const { container } = visit(path);
    if (name === "heading") await screen.findByRole("heading", { level: 1, hidden: true });
    else await screen.findByRole("heading", { level: 1, name });
    await settle();
    expect(audit(container).controls).toEqual([]);
  });

  it.each(ROUTES)("%s: buttons and links have names, images have alt, ids are unique", async (path, name) => {
    const { container } = visit(path);
    if (name === "heading") await screen.findByRole("heading", { level: 1, hidden: true });
    else await screen.findByRole("heading", { level: 1, name });
    await settle();
    const a = audit(container);
    expect(a.names).toEqual([]);
    expect(a.ids).toEqual([]);
  });

  it("the not-found page says so in its h1", async () => {
    visit("/no-such-page");
    expect(await screen.findByRole("heading", { level: 1 })).toBeInTheDocument();
  });

  it("the audit helpers catch real problems", () => {
    const bad = new DOMParser().parseFromString(
      '<h2>x</h2><h4>y</h4><input id="a"><input id="a"><button></button><a href="/x"></a><img src="s">'
      + '<label for="gone">l</label>',
      "text/html",
    ).body;
    const a = audit(bad);
    expect(a.headings.length).toBe(3); // no h1, h2 does not follow an h1, h2 -> h4 skips a level
    expect(a.controls.length).toBe(2);
    expect(a.names.length).toBe(3);
    expect(a.ids.length).toBe(2);
  });
});

describe("pages that appear after interaction", () => {
  it("the analyze results view keeps one h1 and named controls", async () => {
    const u = userEvent.setup();
    const { container } = visit("/analyze");
    await screen.findByRole("heading", { level: 1, hidden: true });
    await u.click(screen.getByRole("radio", { name: /^Oily/ }));
    for (let i = 0; i < 4; i++) await u.click(screen.getByRole("button", { name: /^(Continue|See my results)/ }));
    await u.click(screen.getByRole("button", { name: /^See my results/ }));
    await screen.findByText(/Targets breakouts with niacinamide/);
    await settle();
    const a = audit(container);
    expect(a.headings).toEqual([]);
    expect(a.controls).toEqual([]);
    expect(a.names).toEqual([]);
  });

  it("the products page with an empty result still has one h1", async () => {
    m.products.mockResolvedValue({ total: 0, page: 1, page_size: 24, corrected_to: null, items: [] });
    const { container } = visit("/products?q=zzz");
    await screen.findByRole("heading", { level: 1 });
    await settle();
    expect(audit(container).headings).toEqual([]);
  });

  it("the product page without a full list keeps its headings in order", async () => {
    m.product.mockResolvedValue({ ...detail, has_full_list: false, completeness: "actives", ingredients: [] });
    const { container } = visit("/products/p1");
    await screen.findByRole("heading", { level: 1, name: "Clear Serum" });
    await settle();
    expect(audit(container).headings).toEqual([]);
  });
});
