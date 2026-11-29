import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProductsQuery, ProductsResponse } from "../src/api/types";
import { META, product } from "./fixtures-home-products";

vi.mock("../src/api/client", () => ({
  api: { meta: vi.fn(), products: vi.fn(), recommend: vi.fn(), product: vi.fn() },
}));
import { api } from "../src/api/client";
import Home from "../src/pages/Home";

const m = vi.mocked(api);

function renderHome() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}><MemoryRouter><Home /></MemoryRouter></QueryClientProvider>,
  );
}

const list = (ids: string[]): ProductsResponse => ({
  total: ids.length, page: 1, page_size: 4, corrected_to: null, items: ids.map((i) => product(i)),
});

afterEach(cleanup);
beforeEach(() => {
  vi.resetAllMocks();
  m.meta.mockResolvedValue(META);
  m.products.mockImplementation(async (o?: ProductsQuery) => list([`${o?.category ?? "x"}-1`]));
  m.recommend.mockResolvedValue({
    total: 500, eligible: 100, excluded: { category: 0, budget: 0, restricted: 0, incomplete: 0 },
    results: [{
      product: { ...product("top"), shop_links: [] }, score: 0.87, parts: {},
      reasons: ["Gentle", "For breakouts: salicylic acid"], warnings: ["Strong active"],
    }],
  });
  m.product.mockResolvedValue({
    ...product("top"), claims: [], unmatched_count: 0, description: "", variants: [], shop_links: [], concerns: [], similar: [],
    ingredients: [
      { key: "aqua", name: "Aqua", families: [] as string[] },
      { key: "parfum", name: "Parfum", families: ["fragrance"] },
      { key: "retinol", name: "Retinol", families: ["pregnancy_caution"] },
    ].map((i) => ({ ...i, function: "", cureskin_function: "", eu_restriction: "", comedogenic: null, concerns: {}, product_count: 1 })),
  });
});

describe("Home", () => {
  it("renders the sections with one h1 and the anchor ids", async () => {
    const { container } = renderHome();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    for (const id of ["how", "faq", "data"]) expect(container.querySelector(`#${id}`)).not.toBeNull();
    expect(screen.getByText("Is this a medical diagnosis?")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Browse products" })).toHaveAttribute("href", "/products");
    expect(await screen.findByText("300 products")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Breakouts/ })).toHaveAttribute("href", "/products?concern=acne");
    expect(container.querySelector('[data-meta="products"]')).toHaveTextContent("500");
  });

  it("shows the live example with flagged INCI highlights and the legend", async () => {
    const { container } = renderHome();
    expect(await screen.findByText("Product top")).toBeInTheDocument();
    expect(screen.getByText("For breakouts: salicylic acid")).toBeInTheDocument();
    expect(m.recommend).toHaveBeenCalledWith(expect.objectContaining({ category: "Serum", budget_max: 800, limit: 1 }));
    await waitFor(() => expect(container.querySelectorAll("#pv-inci mark")).toHaveLength(2));
    expect(container.querySelectorAll("#pv-inci mark.warn")).toHaveLength(1);
    expect(container.querySelector("#pv-legend")).not.toHaveClass("hidden");
    expect(screen.getByText("Strong active")).toBeInTheDocument();
  });

  it("removes the match block when the recommend call fails", async () => {
    m.recommend.mockRejectedValue(new Error("boom"));
    const { container } = renderHome();
    await waitFor(() => expect(container.querySelector("#pv-match")).toBeNull());
  });

  it("lets the latest bestseller tab win when an earlier response arrives late", async () => {
    let releaseSerum: (r: ProductsResponse) => void = () => undefined;
    m.products.mockImplementation((o?: ProductsQuery) =>
      o?.category === "Serum"
        ? new Promise<ProductsResponse>((res) => { releaseSerum = res; })
        : Promise.resolve(list([`${o?.category}-1`])));
    renderHome();
    const tabs = screen.getByRole("group", { name: "Product type" });
    await userEvent.click(within(tabs).getByRole("button", { name: "Sunscreen" }));
    expect(await screen.findByText("Product Sunscreen-1")).toBeInTheDocument();
    releaseSerum(list(["Serum-1"]));
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByText("Product Serum-1")).toBeNull();
    expect(screen.getByText("Product Sunscreen-1")).toBeInTheDocument();
    expect(within(tabs).getByRole("button", { name: "Sunscreen" })).toHaveAttribute("aria-pressed", "true");
    expect(within(tabs).getByRole("button", { name: "Serum" })).toHaveAttribute("aria-pressed", "false");
  });
});
