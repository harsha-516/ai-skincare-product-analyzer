import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { ErrorState } from "../../components/ErrorState";
import { ProductCard } from "../../components/ProductCard";
import { SkeletonCards } from "../../components/Skeleton";
import { FAV_CATS } from "../../lib/labels";

/** Bestseller tabs. The query key is the selected tab, so a slow response for an earlier tab can never show. */
export function Favourites() {
  const [cat, setCat] = useState<string>("Serum");
  const q = useQuery({
    queryKey: ["home", "favourites", cat],
    queryFn: () => api.products({ category: cat, sort: "featured", page_size: 4 }),
  });
  return (
    <>
      <div className="section-head">
        <h2>Bestsellers, decoded</h2>
        <div className="row" id="fav-tabs" role="group" aria-label="Product type">
          {FAV_CATS.map((c) => (
            <button key={c} type="button" className="chip" data-c={c} aria-pressed={c === cat} onClick={() => setCat(c)}>{c}</button>
          ))}
        </div>
      </div>
      <div className="product-grid" id="favourites">
        {q.isError ? <ErrorState error={q.error} />
          : q.data ? q.data.items.map((p) => <ProductCard key={p.id} product={p} />)
          : <SkeletonCards count={4} />}
      </div>
    </>
  );
}
