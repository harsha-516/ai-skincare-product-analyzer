import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { IngredientDetail } from "../api/types";
import { ErrorState } from "../components/ErrorState";
import { FamilyTag } from "../components/FamilyTag";
import { Icon } from "../components/Icon";
import { ProductCard } from "../components/ProductCard";
import { Skeleton } from "../components/Skeleton";
import { GUIDES } from "../data/guides";
import { usePageMeta } from "../hooks/usePageTitle";
import { num } from "../lib/format";
import { COMEDO, CONCERN_SHORT } from "../lib/labels";

const CARD_H: React.CSSProperties = { fontStretch: "normal", letterSpacing: "normal", fontSize: "var(--t-md)", fontWeight: 700, lineHeight: 1.3 };

function NotFoundState() {
  return (
    <div className="card empty" style={{ marginTop: 40 }}>
      <div className="icon-badge"><Icon name="search" /></div>
      <h1 style={{ fontSize: "1.4rem" }}>Ingredient not found</h1>
      <p style={{ marginTop: 8 }}>
        <Link className="link" to="/ingredients">Browse the dictionary <Icon name="arrow" /></Link>
      </p>
    </div>
  );
}

function Detail({ i }: { i: IngredientDetail }) {
  const guide = GUIDES.find((g) => g.key === i.key || (g.also ?? []).includes(i.key));
  const concerns = Object.entries(i.concerns).sort((a, b) => b[1] - a[1]);
  const comedo = i.comedogenic == null ? undefined : COMEDO[i.comedogenic];
  return (
    <>
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link to="/ingredients">Ingredients</Link><Icon name="chevron" /><span>{i.name}</span>
      </nav>
      <section className="page-hero" style={{ paddingTop: 24 }}>
        <h1>{i.name}</h1>
        <p className="lead">
          {guide ? guide.body : i.cureskin_function || i.function || "A cosmetic ingredient listed in the EU CosIng inventory."}
        </p>
        <div className="tags" style={{ marginTop: 18 }}>
          {i.families.map((f) => <FamilyTag key={f} family={f} />)}
          {concerns.map(([c, s]) => (
            <span key={c} className={`tag ${s === 1 ? "tag-clay" : ""}`}>
              {s === 1 ? "Targets" : "Supports"} {(CONCERN_SHORT[c] ?? c).toLowerCase()}
            </span>
          ))}
        </div>
      </section>

      <section className="grid grid-3" style={{ paddingBottom: 48 }}>
        <div className="card stack">
          <div className="icon-badge"><Icon name="flask" /></div>
          <h2 style={CARD_H}>What it does</h2>
          <p className="small muted">{i.cureskin_function || "—"}</p>
          {i.function ? <p className="xs subtle">EU CosIng function: {i.function.toLowerCase()}</p> : null}
        </div>
        <div className="card stack">
          <div className="icon-badge"><Icon name="grid" /></div>
          <h2 style={CARD_H}>Pore-clogging rating</h2>
          {i.comedogenic == null ? <p className="small muted">No rating available.</p> : (
            <>
              <div className="row">
                <span className="display" style={{ fontSize: "2.6rem", lineHeight: 1 }}>{i.comedogenic}</span>
                <span className="subtle">/ 5</span>
              </div>
              <p className="small muted">{comedo}</p>
            </>
          )}
        </div>
        <div className="card stack">
          <div className="icon-badge"><Icon name="layers" /></div>
          <h2 style={CARD_H}>How common is it?</h2>
          <div className="row"><span className="display" style={{ fontSize: "2.6rem", lineHeight: 1 }}>{num(i.product_count)}</span></div>
          <p className="small muted">
            products in our catalogue list it{i.eu_restriction ? `. Its use is restricted in the EU (Annex ${i.eu_restriction}).` : "."}
          </p>
        </div>
      </section>

      {guide ? (
        <section className="card card-soft" style={{ marginBottom: 48 }}>
          <div className="grid grid-2">
            <div>
              <h2>How to use it</h2>
              <p className="muted" style={{ marginTop: 8 }}>{guide.name}. {guide.sub}</p>
            </div>
            <div className="stack">
              <p><b>Suits:</b> <span className="muted">{guide.suits}</span></p>
              <p className="muted">{guide.how}</p>
            </div>
          </div>
        </section>
      ) : null}

      {i.top_products.length ? (
        <section>
          <div className="section-head" style={{ marginBottom: 20 }}>
            <div><h2>Products with {i.name}</h2></div>
            <Link className="link" to={`/products?q=${encodeURIComponent(i.name)}`}>
              See all {num(i.product_count)} <Icon name="arrow" />
            </Link>
          </div>
          <div className="product-grid">
            {i.top_products.map((p) => <ProductCard key={p.id} product={p} />)}
          </div>
        </section>
      ) : null}
    </>
  );
}

export default function Ingredient() {
  const { key = "" } = useParams();
  const query = useQuery({
    queryKey: ["ingredient", key],
    queryFn: () => api.ingredient(key),
    enabled: key !== "",
    retry: (count, err) => !(err instanceof ApiError && err.status === 404) && count < 1,
  });
  const i = query.data;
  usePageMeta(i ? `${i.name} — SkinAnalyzer` : "Ingredient — SkinAnalyzer",
    "What this ingredient does, its flags, and the products that contain it.");

  let body;
  if (i) body = <Detail i={i} />;
  else if (query.error instanceof ApiError && query.error.status === 404) body = <NotFoundState />;
  else if (query.isError) body = <ErrorState error={query.error} />;
  else body = <Skeleton height={420} style={{ marginTop: 40 }} />;
  return <main className="container" id="main">{body}</main>;
}
