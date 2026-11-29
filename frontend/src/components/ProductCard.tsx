import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { ProductSummary } from "../api/types";
import { Price } from "./Price";
import { ProductVisual } from "./ProductVisual";

export function ProductCard({ product: p, extra }: { product: ProductSummary; extra?: ReactNode }) {
  const badge = !p.in_stock ? <span className="tag tag-ink">Out of stock</span>
    : p.fragrance_free ? <span className="tag tag-float">Fragrance-free</span> : null;
  const actives = (p.key_actives ?? []).slice(0, 2).map((a) => a.ingredient).join(", ");
  return (
    <Link className="product-card" to={`/products/${encodeURIComponent(p.id)}`}>
      <ProductVisual product={p} badge={badge} width={400} />
      <div className="body">
        <span className="brand">{p.brand}</span>
        <h3>{p.name}</h3>
        {actives ? <span className="actives">{actives}</span> : null}
        {extra}
        <div className="meta">
          <span className="row" style={{ gap: 8 }}><Price price={p.price} mrp={p.mrp} discountPct={p.discount_pct} /></span>
          {p.size ? <span className="xs subtle">{p.size}</span> : null}
        </div>
      </div>
    </Link>
  );
}
