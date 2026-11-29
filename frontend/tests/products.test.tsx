import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProductsQuery, ProductsResponse } from "../src/api/types";
import { META, product } from "./fixtures-home-products";

vi.mock("../src/api/client", () => ({ api: { meta: vi.fn(), products: vi.fn() } }));
import { api } from "../src/api/client";
import Products from "../src/pages/Products";

const m = vi.mocked(api);

function Where() {
  const l = useLocation();
  return <output data-testid="loc">{l.pathname}{l.search}</output>;
}

function renderAt(url: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}><Products /><Where /></MemoryRouter>
    </QueryClientProvider>,
  );
}
const loc = () => screen.getByTestId("loc").textContent;
const lastQuery = (): ProductsQuery => (m.products.mock.calls.at(-1)?.[0] ?? {}) as ProductsQuery;

function respond(total: number, n = 3): ProductsResponse {
  return {
    total, page: 1, page_size: 24, corrected_to: null,
    items: Array.from({ length: n }, (_, i) => product(`p${i}`)),
  };
}

afterEach(cleanup);
beforeEach(() => {
  vi.resetAllMocks();
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  m.meta.mockResolvedValue(META);
  m.products.mockResolvedValue(respond(100));
});

describe("Products", () => {
  it("reads filters from the URL and shows chips, heading and count", async () => {
    renderAt("/products?brand=Alpha&concern=acne&skin_type=oily&max_price=800&avoid=fragrance&sort=price_asc&page=2");
    expect(await screen.findByText("100 products")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Alpha");
    for (const l of ["Alpha", "Breakouts", "Oily skin", "Under ₹800", "No fragrance"]) {
      expect(screen.getByRole("button", { name: `Remove ${l}` })).toBeInTheDocument();
    }
    expect(lastQuery()).toMatchObject({
      brand: ["Alpha"], concern: "acne", skin_type: "oily", max_price: 800, avoid: ["fragrance"], sort: "price_asc",
      page: 2, page_size: 24,
    });
    expect(screen.getByLabelText("Sort by")).toHaveValue("price_asc");
  });

  it("drops unknown concern, skin_type and avoid values and cleans the URL", async () => {
    renderAt("/products?concern=bogus&skin_type=purple&avoid=nonsense&avoid=parabens");
    await screen.findByText("100 products");
    await waitFor(() => expect(loc()).toBe("/products?avoid=parabens"));
    expect(lastQuery()).toMatchObject({ concern: "", skin_type: "", avoid: ["parabens"] });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Every product, decoded");
  });

  it("removes a chip and updates the URL", async () => {
    renderAt("/products?concern=acne&brand=Alpha");
    await screen.findByText("100 products");
    await userEvent.click(screen.getByRole("button", { name: "Remove Breakouts" }));
    await waitFor(() => expect(loc()).toBe("/products?brand=Alpha"));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Alpha");
    await userEvent.click(screen.getByRole("button", { name: "Remove Alpha" }));
    await waitFor(() => expect(loc()).toBe("/products"));
    expect(screen.queryByRole("button", { name: /^Remove/ })).toBeNull();
  });

  it("filters via radios and checkboxes, resetting to page 1, and clears everything", async () => {
    renderAt("/products?page=3");
    await screen.findByText("100 products");
    await userEvent.click(await screen.findByRole("radio", { name: /^Serum/ }));
    await waitFor(() => expect(loc()).toBe("/products?category=Serum"));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Serums");
    await userEvent.click(screen.getByRole("checkbox", { name: /Beta/ }));
    await waitFor(() => expect(loc()).toBe("/products?category=Serum&brand=Beta"));
    await userEvent.click(screen.getByRole("button", { name: "Clear all filters" }));
    await waitFor(() => expect(loc()).toBe("/products"));
  });

  it("debounces search and switches the sort to relevance", async () => {
    renderAt("/products");
    await screen.findByText("100 products");
    const calls = m.products.mock.calls.length;
    await userEvent.type(screen.getByRole("searchbox"), "niacin");
    expect(loc()).toBe("/products");
    expect(m.products.mock.calls.length).toBe(calls);
    await waitFor(() => expect(loc()).toBe("/products?q=niacin&sort=relevance"));
    await waitFor(() => expect(lastQuery()).toMatchObject({ q: "niacin", sort: "relevance" }));
    expect(m.products.mock.calls.length).toBe(calls + 1);
    expect(screen.getByLabelText("Sort by")).toHaveValue("relevance");
  });

  it("paginates with prev/next and numbered buttons", async () => {
    m.products.mockResolvedValue(respond(100, 24));
    renderAt("/products");
    await screen.findByText("100 products");
    const nav = screen.getByRole("navigation", { name: "Pages" });
    expect(nav).toHaveTextContent("5");
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next page" }));
    await waitFor(() => expect(loc()).toBe("/products?page=2"));
    await waitFor(() => expect(lastQuery().page).toBe(2));
    await userEvent.click(await screen.findByRole("button", { name: "5" }));
    await waitFor(() => expect(loc()).toBe("/products?page=5"));
    expect(await screen.findByRole("button", { name: "Next page" })).toBeDisabled();
    expect(window.scrollTo).toHaveBeenCalled();
  });

  it("shows the empty state and an error", async () => {
    m.products.mockResolvedValueOnce(respond(0, 0));
    const { unmount } = renderAt("/products?q=zzz");
    expect(await screen.findByText("No products match")).toBeInTheDocument();
    expect(screen.getByText("0 products")).toBeInTheDocument();
    unmount();
    m.products.mockRejectedValue(new Error("down"));
    renderAt("/products?q=err");
    expect(await screen.findByText("Something went wrong")).toBeInTheDocument();
  });

  it("opens and closes the mobile filter drawer and commits the price slider", async () => {
    renderAt("/products");
    await screen.findByText("100 products");
    const aside = screen.getByRole("complementary", { name: "Filters" });
    expect(aside).not.toHaveClass("open");
    await userEvent.click(screen.getByRole("button", { name: /^Filters$/ }));
    expect(aside).toHaveClass("open");
    await userEvent.click(screen.getByRole("button", { name: "Close filters" }));
    expect(aside).not.toHaveClass("open");
    const slider = screen.getByLabelText("Maximum price");
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      set?.call(slider, "900");
      slider.dispatchEvent(new Event("input", { bubbles: true }));
      slider.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await waitFor(() => expect(loc()).toBe("/products?max_price=900"));
  });
});
