import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { IngredientSummary } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ProductVisual } from "../../components/ProductVisual";
import { Skeleton } from "../../components/Skeleton";
import { money, num } from "../../lib/format";
import { FAMILY_SHORT, RED_FLAGS, SAMPLE_PROFILE } from "../../lib/labels";

function flagCounts(ingredients: IngredientSummary[]): { n: number; reds: number } {
  let n = 0;
  let reds = 0;
  for (const i of ingredients) {
    if (!i.families.length) continue;
    n++;
    if (i.families.some((f) => RED_FLAGS.has(f))) reds++;
  }
  return { n, reds };
}

/** The best match's ingredient list printed like the back of its box. No HTML strings: React elements only. */
function Inci({ ingredients }: { ingredients: IngredientSummary[] }) {
  let n = 0;
  const parts = ingredients.map((i, idx) => {
    const sep = idx === 0 ? null : ", ";
    if (!i.families.length) return <span key={i.key}>{sep}{i.name}</span>;
    const red = i.families.some((f) => RED_FLAGS.has(f));
    const flags = i.families.map((f) => FAMILY_SHORT[f] ?? f).join(", ");
    const style = { "--i": n++ } as React.CSSProperties;
    return (
      <span key={i.key}>{sep}
        <mark className={red ? "warn" : ""} style={style}>{i.name}<span className="sr-only"> (flagged: {flags})</span></mark>
      </span>
    );
  });
  return <p className="inci" id="pv-inci"><b>Ingredients:</b> {parts}.</p>;
}

export function Preview() {
  const rec = useQuery({
    queryKey: ["home", "preview"], queryFn: () => api.recommend(SAMPLE_PROFILE),
    staleTime: Infinity, retry: false,
  });
  const top = rec.data?.results[0];
  const id = top?.product.id;
  const detail = useQuery({
    queryKey: ["home", "preview-detail", id], queryFn: () => api.product(id ?? ""),
    enabled: !!id, staleTime: Infinity, retry: false,
  });
  const ingredients = detail.data?.ingredients ?? [];
  const showMatch = rec.isPending || !!top;
  const p = top?.product;
  const { n: flagged, reds } = flagCounts(ingredients);
  const reason = top ? (top.reasons.find((t) => t.startsWith("For ")) ?? top.reasons[0]) : undefined;

  return (
    <div className="preview">
      <section className="carton" aria-labelledby="carton-title">
        <h2 className="sr-only" id="carton-title">Example analysis</h2>
        <dl className="carton-profile">
          <div><dt>Skin type</dt><dd>Oily</dd></div>
          <div><dt>Concerns</dt><dd>Breakouts, dark spots</dd></div>
          <div><dt>Looking for</dt><dd>Serum under ₹800</dd></div>
          <div><dt>Sensitivity</dt><dd>Highly sensitive</dd></div>
        </dl>
        {showMatch ? (
          <div id="pv-match">
            <div className="pv-head"><span className="rank-label">Best match for this example</span><span className="tag">Live result</span></div>
            {!top || !p ? <Skeleton height={120} /> : (
              <>
                <Link className="pv-main" to={`/products/${encodeURIComponent(p.id)}`}>
                  <ProductVisual product={p} width={200} />
                  <div><div className="pv-brand">{p.brand}</div>
                    <div className="pv-name">{p.name}</div>
                    <div className="pv-price"><b>{money(p.price)}</b> on {p.brand}'s store</div></div>
                  <div className="ring" style={{ "--v": Math.round(top.score * 100) } as React.CSSProperties}>
                    <div><b>{Math.round(top.score * 100)}</b><small>match</small></div>
                  </div>
                </Link>
                <div className="pv-reason">
                  <ul className="check-list">
                    {reason ? <li><Icon name="check" /><span>{reason}</span></li> : null}
                  </ul>
                  <p className="xs subtle" style={{ marginTop: 8 }}>
                    {num((rec.data?.total ?? 0) - (rec.data?.eligible ?? 0))} of {num(rec.data?.total ?? 0)} products filtered out by these rules
                  </p>
                </div>
              </>
            )}
          </div>
        ) : null}
        {ingredients.length ? <Inci ingredients={ingredients} /> : <p className="inci hidden" id="pv-inci"></p>}
        <div className="carton-foot">
          <div><h3 className="is-ok">Free of everything this profile avoids</h3>
            <ul className="check-list" id="pv-free">
              <li><Icon name="check" /> Added fragrance</li>
              <li><Icon name="check" /> Essential oils</li>
              <li><Icon name="check" /> Drying alcohols</li>
            </ul></div>
          <div id="pv-warn" className={top?.warnings.length ? "" : "hidden"}>
            {top?.warnings.length ? (
              <>
                <h3 className="is-warn">Worth knowing</h3>
                <ul className="check-list">
                  {top.warnings.map((t) => <li key={t}><Icon name="alert" /><span>{t}</span></li>)}
                </ul>
              </>
            ) : null}
          </div>
        </div>
      </section>
      <div className={`carton-legend${flagged ? "" : " hidden"}`} id="pv-legend">
        <span className={`lg-mark${flagged === reds ? " hidden" : ""}`}><i></i>Flagged ingredient</span>
        <span className={`lg-warn${reds ? "" : " hidden"}`}><i className="warn"></i>Flagged for pregnancy caution or as a strong active</span>
      </div>
    </div>
  );
}
