import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { IngredientSummary, Meta } from "../src/api/types";

vi.mock("../src/api/client", async (orig) => {
  const actual = await orig<typeof import("../src/api/client")>();
  return { ...actual, api: { meta: vi.fn(), ingredients: vi.fn(), ingredient: vi.fn() } };
});

import { api } from "../src/api/client";
import { GUIDES } from "../src/data/guides";
import Ingredients from "../src/pages/Ingredients";

const mk = (n: number): IngredientSummary => ({
  key: `ing ${n}`, name: `Ing ${n}`, function: "SOLVENT", cureskin_function: "", eu_restriction: n === 0 ? "V" : "",
  comedogenic: n === 0 ? 4 : null, families: n === 0 ? ["fragrance"] : [], concerns: {}, product_count: 1000 + n,
});

afterEach(cleanup);
beforeEach(() => {
  vi.mocked(api.meta).mockResolvedValue(
    { ingredients: 3626, families: { fragrance: "Fragrance", sulfates: "Sulfates" } } as unknown as Meta,
  );
  vi.mocked(api.ingredient).mockResolvedValue({ product_count: 7 } as never);
  vi.mocked(api.ingredients).mockImplementation(async (o = {}) => {
    const all = o.q === "none" ? [] : Array.from({ length: 45 }, (_, n) => mk(n));
    const offset = o.offset ?? 0;
    return { total: all.length, items: all.slice(offset, offset + (o.limit ?? 30)) };
  });
});

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter><Ingredients /></MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Ingredients page", () => {
  it("renders one h1, guide cards with counts, and the first page of rows", async () => {
    renderPage();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(await screen.findByText("Showing 30 of 45")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ing 0" })).toHaveAttribute("href", "/ingredients/ing%200");
    expect(screen.getByText("EU restricted, Annex V")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "1,000" })).toHaveAttribute("href", "/products?q=Ing%200");
    expect((await screen.findAllByText("in 7 products")).length).toBe(GUIDES.length);
    expect(await screen.findByText("3,626")).toBeInTheDocument();
  });

  it("filters guide cards by concern with aria-pressed chips", async () => {
    const user = userEvent.setup();
    renderPage();
    const all = screen.getByRole("button", { name: "All" });
    expect(all).toHaveAttribute("aria-pressed", "true");
    const total = screen.getAllByRole("article").length;
    await user.click(screen.getByRole("button", { name: "Dryness" }));
    expect(screen.getByRole("button", { name: "Dryness" })).toHaveAttribute("aria-pressed", "true");
    expect(all).toHaveAttribute("aria-pressed", "false");
    const filtered = screen.getAllByRole("article");
    expect(filtered.length).toBe(GUIDES.filter((g) => g.concerns.includes("dryness")).length);
    expect(filtered.length).toBeLessThan(total);
  });

  it("shows more, searches (debounced) and filters by flag", async () => {
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("Showing 30 of 45");
    await user.click(screen.getByRole("button", { name: "Show more" }));
    expect(await screen.findByText("Showing 45 of 45")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show more", hidden: true })).toHaveClass("hidden");

    await user.type(screen.getByRole("searchbox", { name: "Search ingredients" }), "none");
    expect(await screen.findByText("No ingredient matches your search.")).toBeInTheDocument();
    expect(vi.mocked(api.ingredients)).toHaveBeenLastCalledWith(expect.objectContaining({ q: "none", limit: 30, offset: 0 }));

    await user.selectOptions(screen.getByLabelText("Flag"), "sulfates");
    await waitFor(() =>
      expect(vi.mocked(api.ingredients)).toHaveBeenLastCalledWith(expect.objectContaining({ family: "sulfates" })));
  });
});
