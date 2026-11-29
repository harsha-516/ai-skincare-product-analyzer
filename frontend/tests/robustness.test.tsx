import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, Link, useParams } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "../src/components/ErrorBoundary";
import { Layout, safeDecode } from "../src/components/Layout";
import { usePageMeta } from "../src/hooks/usePageTitle";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

beforeEach(() => { window.scrollTo = vi.fn() as unknown as typeof window.scrollTo; });
afterEach(cleanup);

describe("safeDecode", () => {
  it("decodes valid sequences and returns malformed ones unchanged", () => {
    expect(safeDecode("a%20b")).toBe("a b");
    expect(safeDecode("%E0%A4%A")).toBe("%E0%A4%A");
  });
});

describe("Layout with a malformed hash", () => {
  it("renders the page instead of throwing", () => {
    render(
      <MemoryRouter initialEntries={["/products#%E0%A4%A"]}>
        <Routes><Route element={<Layout />}><Route path="products" element={<main><h1>Products</h1></main>} /></Route></Routes>
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Products" })).toBeInTheDocument();
    expect(screen.getByRole("contentinfo")).toBeInTheDocument();
  });
});

describe("footer headings", () => {
  it("are h2 so no page skips a level", () => {
    render(
      <MemoryRouter><Routes><Route element={<Layout />}><Route index element={<main><h1>Home</h1></main>} /></Route></Routes></MemoryRouter>,
    );
    const footer = screen.getByRole("contentinfo");
    expect([...footer.querySelectorAll("h2")].map((h) => h.textContent)).toEqual(["Explore", "Shop by concern", "Information"]);
    expect(footer.querySelector("h3")).toBeNull();
  });
});

function Boom(): never { throw new Error("kaboom"); }

describe("ErrorBoundary", () => {
  it("shows the error state with a reload button and resets on route change", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    render(
      <MemoryRouter initialEntries={["/bad"]}>
        <Routes>
          <Route element={<Layout />}>
            <Route path="bad" element={<Boom />} />
            <Route path="ok" element={<main><h1>Fine</h1></main>} />
          </Route>
        </Routes>
        <Link to="/ok">go ok</Link>
      </MemoryRouter>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("kaboom");
    expect(screen.getByRole("button", { name: "Reload page" })).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument(); // header and footer survive
    await userEvent.setup().click(screen.getByRole("link", { name: "go ok" }));
    expect(await screen.findByRole("heading", { name: "Fine" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("renders children when nothing throws", () => {
    render(<ErrorBoundary><p>hello</p></ErrorBoundary>);
    expect(screen.getByText("hello")).toBeInTheDocument();
  });
});

describe("usePageMeta", () => {
  function Page({ d }: { d: string }) { usePageMeta("T — SkinAnalyzer", d); return null; }
  it("sets the title and creates or updates the description tag", () => {
    document.head.querySelector('meta[name="description"]')?.remove();
    const { rerender } = render(<Page d="first" />);
    expect(document.title).toBe("T — SkinAnalyzer");
    expect(document.head.querySelector('meta[name="description"]')).toHaveAttribute("content", "first");
    rerender(<Page d="second" />);
    expect(document.head.querySelectorAll('meta[name="description"]')).toHaveLength(1);
    expect(document.head.querySelector('meta[name="description"]')).toHaveAttribute("content", "second");
  });

  it("every page file sets a description", () => {
    const dir = join(__dirname, "..", "src", "pages");
    for (const f of readdirSync(dir).filter((x) => x.endsWith(".tsx") && statSync(join(dir, x)).isFile())) {
      expect(readFileSync(join(dir, f), "utf8"), f).toContain("usePageMeta(");
    }
  });
});

describe("no invented numbers", () => {
  it("no hard-coded catalogue counts in src", () => {
    const walk = (d: string): string[] => readdirSync(d).flatMap((n) => {
      const p = join(d, n);
      return statSync(p).isDirectory() ? walk(p) : p.endsWith(".tsx") || p.endsWith(".ts") ? [p] : [];
    });
    for (const f of walk(join(__dirname, "..", "src"))) {
      const text = readFileSync(f, "utf8").replace(/\/\*\*.*?\*\//g, "");
      expect(text, f).not.toMatch(/"1,829"|"3,626"|\?\? 449/);
    }
  });
});


describe("ingredient route with an encoded slash", () => {
  function Key() { return <p data-testid="k">{useParams().key}</p>; }
  it("passes the decoded key (with the slash) to the page", () => {
    const key = "acrylates/c10-30 alkyl acrylate crosspolymer";
    render(
      <MemoryRouter initialEntries={[`/ingredients/${encodeURIComponent(key)}`]}>
        <Routes><Route path="ingredients/:key" element={<Key />} /></Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("k")).toHaveTextContent(key);
  });
});
