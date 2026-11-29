import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Meta, ProductDetail } from "../src/api/types";

vi.mock("../src/api/client", async (orig) => {
  const actual = await orig<typeof import("../src/api/client")>();
  return { ...actual, api: { product: vi.fn(), meta: vi.fn(), ingredient: vi.fn(), ingredients: vi.fn() } };
});

import { ApiError, api } from "../src/api/client";
import Ingredient from "../src/pages/Ingredient";
import Product from "../src/pages/Product";

const base = {
  id: "p1", name: "Clear Serum", brand: "Acme", category: "Serum", price: 499, mrp: 699, effective_price: 499,
  discount_pct: 29, size: "30 ml", url: "https://acme.example/p1", image: "", store: "acme.example", in_stock: false,
  rating: null, reviews: 0, skin_types: ["oily"], families: ["fragrance", "sulfates"], completeness: "complete" as const,
  has_full_list: true, ingredient_count: 2, key_actives: [{ ingredient: "Niacinamide", concerns: ["acne"] }],
  fragrance_free: false,
};

const product: ProductDetail = {
  ...base,
  claims: ["Vegan"], unmatched_count: 0, description: "A light serum.", variants: [],
  shop_links: [{ store: "official", label: "Acme", url: "https://acme.example/p1", exact: true }],
  concerns: [{ concern: "acne", label: "Acne", strength: 1, evidence: ["Niacinamide"] }],
  ingredients: [
    { key: "niacinamide", name: "Niacinamide", function: "", cureskin_function: "Evens tone", eu_restriction: "", comedogenic: 0, families: [], concerns: {}, product_count: 5 },
    { key: "a/b c", name: "Weird Name", function: "Solvent", cureskin_function: "", eu_restriction: "", comedogenic: null, families: ["fragrance"], concerns: {}, product_count: 1 },
  ],
  similar: [{ ...base, id: "p2", name: "Other Serum", similarity: 0.42 }],
};

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/products/:id" element={<Product />} />
          <Route path="/ingredients/:key" element={<Ingredient />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(cleanup);
beforeEach(() => {
  vi.mocked(api.meta).mockResolvedValue({ stores: { Acme: { fetched: "2026-11-05" } } } as unknown as Meta);
});

describe("Product page", () => {
  it("renders facts, flags, encoded ingredient links, similar products", async () => {
    vi.mocked(api.product).mockResolvedValue(product);
    renderAt("/products/p1");
    expect(await screen.findByRole("heading", { level: 1, name: "Clear Serum" })).toBeInTheDocument();
    expect(document.title).toBe("Clear Serum by Acme — SkinAnalyzer");
    expect(screen.getAllByText("Out of stock").length).toBeGreaterThan(0);
    expect(screen.getAllByText("30 ml").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Full list").length).toBeGreaterThan(0);
    expect(await screen.findByText(/updated 5 Nov 2026/)).toBeInTheDocument();
    expect(screen.getByText("Worth knowing")).toBeInTheDocument();
    expect(screen.getByText(/most common causes of skin reactions/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Buy on Acme for ₹499/ })).toHaveAttribute("href", "https://acme.example/p1");
    expect(screen.getByRole("link", { name: "Check if it suits me" })).toHaveAttribute("href", "/analyze");
    expect(screen.getByRole("link", { name: "Weird Name" })).toHaveAttribute("href", "/ingredients/a%2Fb%20c");
    const row = screen.getByRole("link", { name: "Niacinamide" }).closest("tr");
    expect(within(row as HTMLElement).getByText("Key active")).toBeInTheDocument();
    expect(screen.getByText("42% ingredient overlap")).toBeInTheDocument();
    expect(screen.getByText("2 ingredients, decoded")).toBeInTheDocument();
    expect(screen.queryByText(/See the pack/)).not.toBeInTheDocument();
  });

  it("shows the notice when there is no full list", async () => {
    vi.mocked(api.product).mockResolvedValue({ ...product, has_full_list: false, completeness: "actives", ingredients: [] });
    renderAt("/products/p1");
    expect(await screen.findByText(/Key actives: Niacinamide\. See the pack for the full ingredient list\./)).toBeInTheDocument();
    expect(screen.getByText("Key actives", { selector: "b" })).toBeInTheDocument();
  });

  it("shows the 404 state", async () => {
    vi.mocked(api.product).mockRejectedValue(new ApiError(404, "not found"));
    renderAt("/products/nope");
    expect(await screen.findByRole("heading", { level: 1, name: "Product not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Back to all products/ })).toHaveAttribute("href", "/products");
  });

  it("shows an error state for other failures", async () => {
    vi.mocked(api.product).mockRejectedValue(new ApiError(500, "boom"));
    renderAt("/products/p1");
    expect(await screen.findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent("Something went wrong");
  });
});

describe("Ingredient page", () => {
  const ing = {
    key: "niacinamide", name: "Niacinamide", function: "SKIN CONDITIONING", cureskin_function: "Evens tone",
    eu_restriction: "III", comedogenic: 0, families: [], concerns: { acne: 1, redness: 0.5 }, product_count: 1234,
    family_labels: {}, top_products: [{ ...base, id: "p9", name: "Top Pick" }],
  };

  it("renders detail, rating, restriction and products link", async () => {
    vi.mocked(api.ingredient).mockResolvedValue(ing);
    renderAt("/ingredients/niacinamide");
    expect(await screen.findByRole("heading", { level: 1, name: "Niacinamide" })).toBeInTheDocument();
    expect(document.title).toBe("Niacinamide — SkinAnalyzer");
    expect(screen.getByText("Targets breakouts")).toBeInTheDocument();
    expect(screen.getByText("Supports redness")).toBeInTheDocument();
    expect(screen.getByText("Won't clog pores")).toBeInTheDocument();
    expect(screen.getByText(/Annex III/)).toBeInTheDocument();
    expect(screen.getByText("EU CosIng function: skin conditioning")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /See all 1,234/ })).toHaveAttribute("href", "/products?q=Niacinamide");
    expect(screen.getByText("Top Pick")).toBeInTheDocument();
    expect(screen.getByText("How to use it")).toBeInTheDocument();
  });

  it("says when there is no pore-clogging rating", async () => {
    vi.mocked(api.ingredient).mockResolvedValue({ ...ing, comedogenic: null, top_products: [] });
    renderAt("/ingredients/niacinamide");
    expect(await screen.findByText("No rating available.")).toBeInTheDocument();
  });

  it("shows the 404 state", async () => {
    vi.mocked(api.ingredient).mockRejectedValue(new ApiError(404, "nope"));
    renderAt("/ingredients/zzz");
    expect(await screen.findByRole("heading", { level: 1, name: "Ingredient not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Browse the dictionary/ })).toHaveAttribute("href", "/ingredients");
  });
});
