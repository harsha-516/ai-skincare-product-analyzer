import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { Icon } from "../components/Icon";
import { ProductCard } from "../components/ProductCard";
import { SkeletonCards } from "../components/Skeleton";
import { useMeta } from "../hooks/useMeta";
import { usePageMeta } from "../hooks/usePageTitle";
import { money, num } from "../lib/format";
import { CONCERN_SHORT, FAMILY_SHORT, PRODUCTS_PAGE_SIZE, PRODUCTS_SKIN } from "../lib/labels";
import { Filters } from "./products/Filters";
import { buildParams, parseParams, type FilterState } from "./products/params";

const DEFAULTS: FilterState = {
  q: "", category: "", concern: "", skin_type: "", max_price: "", brand: [], avoid: [], sort: "featured", page: 1,
};

function Pagination({ total, cur, onPage }: { total: number; cur: number; onPage: (n: number) => void }) {
  const pages = Math.ceil(total / PRODUCTS_PAGE_SIZE);
  if (pages <= 1) return <nav className="pagination" id="pagination" aria-label="Pages"></nav>;
  const nums = [...new Set([1, cur - 1, cur, cur + 1, pages])].filter((n) => n >= 1 && n <= pages).sort((a, b) => a - b);
  const items: React.ReactNode[] = [];
  let last = 0;
  for (const n of nums) {
    if (n - last > 1) items.push(<span key={`gap${n}`} className="subtle">…</span>);
    items.push(
      <button key={n} type="button" className={`btn btn-sm ${n === cur ? "btn-primary" : ""}`} style={{ minWidth: 40 }}
        aria-current={n === cur ? "page" : undefined} onClick={() => onPage(n)}>{n}</button>,
    );
    last = n;
  }
  return (
    <nav className="pagination" id="pagination" aria-label="Pages">
      <button type="button" className="btn btn-sm btn-icon" disabled={cur === 1} aria-label="Previous page" onClick={() => onPage(cur - 1)}><Icon name="back" /></button>
      {items}
      <button type="button" className="btn btn-sm btn-icon" disabled={cur === pages} aria-label="Next page" onClick={() => onPage(cur + 1)}><Icon name="arrow" /></button>
    </nav>
  );
}

export default function Products() {
  usePageMeta("Products — SkinAnalyzer",
    "Browse face-care products by concern, skin type, price and the ingredients you avoid. Every ingredient list decoded.");
  const [searchParams, setSearchParams] = useSearchParams();
  const state = useMemo(() => parseParams(searchParams), [searchParams]);
  const { data: meta } = useMeta();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [qInput, setQInput] = useState(state.q);
  const catalogue = useRef<HTMLDivElement>(null);

  // Latest state for callbacks (the debounced search fires after the render that scheduled it).
  const stateRef = useRef(state);
  stateRef.current = state;

  const update = (patch: Partial<FilterState>) => {
    setSearchParams(buildParams({ ...stateRef.current, ...patch }), { replace: true });
  };

  // Rewrite the URL when it holds values that were dropped (unknown concern etc.), like the legacy syncUrl.
  const canonical = buildParams(state).toString();
  useEffect(() => {
    if (canonical !== searchParams.toString()) setSearchParams(new URLSearchParams(canonical), { replace: true });
  }, [canonical, searchParams, setSearchParams]);

  // The URL is the source of truth: follow it when it changes from outside (footer links, chips, back button).
  useEffect(() => setQInput(state.q), [state.q]);

  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const onSearch = (value: string) => {
    setQInput(value);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const q = value.trim();
      const cur = stateRef.current;
      if (q === cur.q) return;
      update({ q, sort: q && cur.sort === "featured" ? "relevance" : cur.sort, page: 1 });
    }, 220);
  };

  const query = useQuery({
    queryKey: ["products", canonical],
    queryFn: () => api.products({
      q: state.q, category: state.category, concern: state.concern, skin_type: state.skin_type,
      max_price: state.max_price ? Number(state.max_price) : undefined,
      brand: state.brand, avoid: state.avoid, sort: state.sort, page: state.page, page_size: PRODUCTS_PAGE_SIZE,
    }),
    placeholderData: keepPreviousData,
  });
  const r = query.data;

  const chips: [string, string][] = [];
  state.brand.forEach((b) => chips.push([`brand:${b}`, b]));
  if (state.category) chips.push(["category", state.category]);
  if (state.concern) chips.push(["concern", CONCERN_SHORT[state.concern] ?? state.concern]);
  if (state.skin_type) chips.push(["skin_type", `${PRODUCTS_SKIN[state.skin_type] ?? state.skin_type} skin`]);
  if (state.max_price) chips.push(["max_price", `Under ${money(state.max_price)}`]);
  state.avoid.forEach((f) => chips.push([`avoid:${f}`, `No ${(FAMILY_SHORT[f] ?? f).toLowerCase()}`]));

  const removeChip = (k: string) => {
    if (k.startsWith("avoid:")) update({ avoid: state.avoid.filter((f) => f !== k.slice(6)), page: 1 });
    else if (k.startsWith("brand:")) update({ brand: state.brand.filter((b) => b !== k.slice(6)), page: 1 });
    else update({ [k]: "", page: 1 });
  };

  const title = state.brand.length === 1 ? (state.brand[0] ?? "")
    : state.concern ? `For ${(CONCERN_SHORT[state.concern] ?? state.concern).toLowerCase()}`
    : state.category ? `${state.category}s` : "Every product, decoded";

  const goPage = (n: number) => {
    update({ page: n });
    const top = (catalogue.current?.offsetTop ?? 0) - 90;
    window.scrollTo({ top, behavior: "smooth" });
  };

  const clear = () => {
    setQInput("");
    setSearchParams(buildParams(DEFAULTS), { replace: true });
  };

  const loading = query.isPending || query.isPlaceholderData;

  return (
    <main className="container" id="main">
      <section className="page-hero">
        <h1 id="page-title">{title}</h1>
        <p className="lead">Real products from India's skincare brands, with prices from each brand's official store. Filter by brand,
          concern, skin type, price and the ingredients you avoid.</p>
      </section>

      <div className="catalogue" ref={catalogue}>
        <Filters meta={meta} state={state} open={filtersOpen} onClose={() => setFiltersOpen(false)}
          onChange={update} onClear={clear} />

        <div>
          <div className="toolbar">
            <button type="button" className="btn btn-sm filter-btn" id="open-filters" onClick={() => setFiltersOpen(true)}><Icon name="filter" /> Filters</button>
            <label className="input-icon"><span className="sr-only">Search</span><Icon name="search" />
              <input className="input" id="q" type="search" placeholder="Search products, brands or ingredients" autoComplete="off"
                value={qInput} onChange={(e) => onSearch(e.target.value)} /></label>
            <label className="sr-only" htmlFor="sort">Sort by</label>
            <select className="select" id="sort" value={state.sort}
              onChange={(e) => update({ sort: e.target.value as FilterState["sort"], page: 1 })}>
              <option value="featured">Featured</option>
              <option value="price_asc">Price: low to high</option>
              <option value="price_desc">Price: high to low</option>
              <option value="discount">Biggest discount</option>
              <option value="relevance">Best match for search</option>
            </select>
          </div>
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 16 }}>
            <p className="small muted" id="count" aria-live="polite">
              {r ? (
                <>
                  {num(r.total)} product{r.total === 1 ? "" : "s"}
                  {r.corrected_to ? <>. No exact match for “{state.q}”, showing <b>{r.corrected_to}</b></> : null}
                </>
              ) : query.isError ? "" : "Loading…"}
            </p>
            <div className="tags" id="active-filters">
              {chips.map(([k, l]) => (
                <span key={k} className="tag tag-line" style={{ height: 30, paddingRight: 4 }}>{l}
                  <button type="button" className="btn-ghost" aria-label={`Remove ${l}`} onClick={() => removeChip(k)}
                    style={{ border: 0, background: "none", display: "grid", placeItems: "center", width: 22, height: 22 }}><Icon name="x" /></button>
                </span>
              ))}
            </div>
          </div>
          <div className="product-grid" id="grid">
            {query.isError ? <ErrorState error={query.error} />
              : loading ? <SkeletonCards count={8} />
              : r && r.items.length ? r.items.map((x) => <ProductCard key={x.id} product={x} />)
              : (
                <div className="card empty" style={{ gridColumn: "1/-1" }}>
                  <div className="icon-badge"><Icon name="search" /></div>
                  <h3>No products match</h3>
                  <p className="muted small" style={{ marginTop: 6 }}>Try removing a filter or searching for something broader.</p>
                </div>
              )}
          </div>
          <Pagination total={r?.total ?? 0} cur={state.page} onPage={goPage} />
          <div className="notice" style={{ marginTop: 40 }}><Icon name="info" /><span>Prices are from each brand's official store on the date shown on
            the product page, and can change. Use "Compare on" to check Amazon, Flipkart, Nykaa, Myntra, Meesho and Purplle before you buy.</span></div>
        </div>
      </div>
    </main>
  );
}
