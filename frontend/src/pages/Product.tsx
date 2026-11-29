import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { ProductDetail } from "../api/types";
import { ErrorState } from "../components/ErrorState";
import { Icon } from "../components/Icon";
import { ProductCard } from "../components/ProductCard";
import { ProductVisual } from "../components/ProductVisual";
import { ShopLinks } from "../components/ShopLinks";
import { Skeleton } from "../components/Skeleton";
import { useMeta } from "../hooks/useMeta";
import { usePageMeta } from "../hooks/usePageTitle";
import { money } from "../lib/format";
import { FAMILY_SHORT, FLAG_NOTE, LIST_QUALITY } from "../lib/labels";
import { ConcernBars } from "./product/ConcernBars";
import { IngredientTable } from "./product/IngredientTable";

const H3_LOOK: React.CSSProperties = { fontStretch: "normal", letterSpacing: "normal" };

function NotFoundState() {
  return (
    <div className="card empty" style={{ marginTop: 40 }}>
      <div className="icon-badge"><Icon name="search" /></div>
      <h1 style={{ fontSize: "1.4rem" }}>Product not found</h1>
      <p className="muted small" style={{ marginTop: 8 }}>
        <Link className="link" to="/products">Back to all products <Icon name="arrow" /></Link>
      </p>
    </div>
  );
}

function Detail({ p }: { p: ProductDetail }) {
  const meta = useMeta();
  const fetched = meta.data?.stores?.[p.brand]?.fetched;
  const fetchedText = fetched
    ? new Date(fetched).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
    : "";
  const flags = p.families.filter((f) => FLAG_NOTE[f]);
  return (
    <>
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link to="/products">Products</Link><Icon name="chevron" />
        <Link to={`/products?category=${encodeURIComponent(p.category)}`}>{p.category}</Link><Icon name="chevron" />
        <span>{p.brand}</span>
      </nav>

      <section className="detail">
        <ProductVisual product={p} width={900}
          badge={!p.in_stock ? <span className="tag tag-ink">Out of stock</span> : undefined} />
        <div>
          <span className="eyebrow">{p.brand}</span>
          <h1>{p.name}</h1>
          <div className="row" style={{ gap: 12, alignItems: "baseline" }}>
            <span className="price" style={{ fontSize: "1.6rem" }}>{money(p.price)}{p.mrp ? <s>{money(p.mrp)}</s> : null}</span>
            {p.discount_pct ? <span className="off">{p.discount_pct}% off</span> : null}
            <span className="xs subtle">on {p.store}{fetchedText ? `, updated ${fetchedText}` : ""}</span>
          </div>
          {p.variants.length > 1 ? (
            <div className="variants">
              {p.variants.map((v, i) => (
                <span key={`${v.title}-${i}`} className="variant">{v.title}<b>{money(v.price)}</b></span>
              ))}
            </div>
          ) : null}
          <div className="tags" style={{ marginTop: 16 }}>
            <span className="tag">{p.category}</span>
            {p.fragrance_free ? <span className="tag tag-sage">Fragrance-free</span> : null}
            {p.skin_types.map((s) => <span key={s} className="tag tag-line">{s} skin</span>)}
            {p.claims.slice(0, 4).map((c) => <span key={c} className="tag tag-line">{c}</span>)}
          </div>
          <div className="kv">
            <div><span>Size</span><b>{p.size || "—"}</b></div>
            <div><span>Ingredients</span><b>{p.has_full_list ? p.ingredient_count : "—"}</b></div>
            <div><span>Ingredient list</span><b>{LIST_QUALITY[p.completeness]}</b></div>
          </div>
          <div className="card card-soft" style={{ padding: 20 }}>
            <h2 className="h-sm" style={{ ...H3_LOOK, marginBottom: 12 }}>Where to buy</h2>
            <ShopLinks product={p} />
            <p className="xs subtle" style={{ marginTop: 12 }}>
              The brand link opens this exact product. The other buttons find it on that store.
            </p>
          </div>
          <div className="row" style={{ marginTop: 16 }}><Link className="btn" to="/analyze">Check if it suits me</Link></div>
          {flags.length ? (
            <div className="stack" style={{ marginTop: 28, "--gap": "8px" } as React.CSSProperties}>
              <h2 className="h-sm" style={H3_LOOK}>Worth knowing</h2>
              {flags.map((f) => (
                <div key={f} className="notice" style={{ padding: "12px 14px" }}>
                  <Icon name="alert" />
                  <span><b style={{ color: "var(--ink)" }}>{FAMILY_SHORT[f] ?? f}.</b> {FLAG_NOTE[f]}</span>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      </section>

      {p.concerns.length ? <ConcernBars concerns={p.concerns} description={p.description} /> : null}
      <IngredientTable p={p} />

      {p.similar.length ? (
        <section style={{ paddingBottom: 24 }}>
          <div className="section-head" style={{ marginBottom: 20 }}>
            <div><h2>Products with a similar ingredient list</h2></div>
          </div>
          <div className="product-grid">
            {p.similar.map((s) => (
              <ProductCard key={s.id} product={s}
                extra={<span className="xs subtle">{Math.round(s.similarity * 100)}% ingredient overlap</span>} />
            ))}
          </div>
        </section>
      ) : null}
    </>
  );
}

export default function Product() {
  const { id = "" } = useParams();
  const query = useQuery({
    queryKey: ["product", id],
    queryFn: () => api.product(id),
    enabled: id !== "",
    retry: (count, err) => !(err instanceof ApiError && err.status === 404) && count < 1,
  });
  const p = query.data;
  usePageMeta(p ? `${p.name} by ${p.brand} — SkinAnalyzer` : "Product — SkinAnalyzer",
    "Full ingredient breakdown, key actives, flagged ingredients and similar products.");

  let body;
  if (p) body = <Detail p={p} />;
  else if (query.error instanceof ApiError && query.error.status === 404) body = <NotFoundState />;
  else if (query.isError) body = <ErrorState error={query.error} />;
  else body = (
    <div className="detail" aria-busy="true">
      <Skeleton style={{ aspectRatio: "1" }} /><Skeleton height={420} />
    </div>
  );
  return <main className="container" id="main">{body}</main>;
}
