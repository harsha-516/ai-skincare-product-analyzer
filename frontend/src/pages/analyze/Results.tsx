import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import type { Profile, RecommendResponse, Recommendation } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Price } from "../../components/Price";
import { ProductVisual } from "../../components/ProductVisual";
import { Ring } from "../../components/Ring";
import { ShopLinks } from "../../components/ShopLinks";
import { money, num } from "../../lib/format";
import { ANY_PRICE, CONCERN_SHORT, FAMILY_SHORT, FUNNEL, PART, SKIN } from "../../lib/labels";

export interface AppliedAi { skin?: string; acne?: boolean }

function summaryTags(u: Profile, avoidNames: readonly string[]): string[] {
  const skin = SKIN.find((s) => s[0] === u.skin_type)?.[1] ?? u.skin_type;
  return [
    `${skin} skin`,
    u.sensitivity === "high" ? "Highly sensitive" : null,
    ...u.concerns.map((c) => CONCERN_SHORT[c] ?? c),
    ...Object.keys(u.scan ?? {}).map((c) => `Photo: ${(CONCERN_SHORT[c] ?? c).toLowerCase()}`),
    u.category === "any" ? "Any product type" : u.category,
    u.budget_max >= ANY_PRICE ? "Any price" : `${money(u.budget_min)}–${money(u.budget_max)}`,
    ...u.avoid_families.map((f) => `No ${(FAMILY_SHORT[f] ?? f).toLowerCase()}`),
    ...avoidNames.map((n) => `No ${n}`),
  ].filter((x): x is string => !!x);
}

/** One line when the photo suggestions were applied and the answers still match them. */
function aiResultsLine(u: Profile, applied: AppliedAi | null): string {
  if (!applied) return "";
  const skin = !!applied.skin && u.skin_type === applied.skin;
  const acne = !!applied.acne && u.concerns.includes("acne");
  if (!skin && !acne) return "";
  const what = skin && acne ? "Skin type and breakouts were" : skin ? "Skin type was" : "Breakouts were";
  return `${what} detected by AI skin scan and confirmed by you.`;
}

function ResultCard({ r, i }: { r: Recommendation; i: number }) {
  const p = r.product;
  const score = Math.round(r.score * 100);
  const to = `/products/${encodeURIComponent(p.id)}`;
  return (
    <article className="result" tabIndex={-1} data-rank={i}>
      <Link to={to}><ProductVisual product={p} /></Link>
      <div>
        <div className="result-top">
          <div>
            <span className="rank-label">{i === 0 ? "Best match" : `Match #${i + 1}`}</span>
            <h3><Link to={to}>{p.name}</Link></h3>
            <div className="row small muted" style={{ marginTop: 6, gap: 10 }}>{p.brand}{p.size ? `, ${p.size}` : ""}</div>
            <div className="row" style={{ marginTop: 8, gap: 8 }}>
              <Price price={p.price} mrp={p.mrp} discountPct={p.discount_pct} />
            </div>
          </div>
          <Ring value={score} size={72} />
        </div>
        <ul className="reasons">
          {r.reasons.map((t) => <li key={`r-${t}`}><Icon name="check" /><span>{t}</span></li>)}
          {r.warnings.map((t) => <li className="warn" key={`w-${t}`}><Icon name="alert" /><span>{t}</span></li>)}
        </ul>
        <div className="bars">
          {Object.entries(r.parts).flatMap(([k, v]) => {
            const label = PART[k];
            if (!label || typeof v !== "number") return [];
            return [(
              <div key={k}>
                <div className="bar-label"><span>{label[0]}</span><b>{Math.round(v * 100)}%</b></div>
                <div className="bar"><i style={{ width: `${v * 100}%` }} /></div>
              </div>
            )];
          })}
        </div>
        <div className="row result-actions" style={{ alignItems: "flex-start", gap: 16 }}>
          <ShopLinks product={p} compact />
          <Link className="btn btn-sm" to={to}>View details</Link>
        </div>
      </div>
    </article>
  );
}

export function Results({ data, profile, avoidNames, applied, busy = false, onEdit, onMore }: {
  data: RecommendResponse;
  profile: Profile;
  avoidNames: readonly string[];
  applied: AppliedAi | null;
  /** A request is in flight: the "Show 5 more" button is disabled. */
  busy?: boolean;
  onEdit: () => void;
  onMore: () => void;
}) {
  const removed = data.total - data.eligible;
  // After "Show 5 more", move focus to the first new card so keyboard and screen-reader users land on it.
  const shown = useRef(data.results.length);
  useEffect(() => {
    const before = shown.current;
    shown.current = data.results.length;
    if (data.results.length > before) {
      document.querySelector<HTMLElement>(`#result-list [data-rank="${before}"]`)?.focus();
    }
  }, [data.results.length]);
  const aiLine = aiResultsLine(profile, applied);
  const parts = FUNNEL.filter(([k]) => data.excluded[k]);
  return (
    <>
      <div className="results-head">
        <div>
          <span className="eyebrow">Your shortlist</span>
          <h2 style={{ fontSize: "clamp(2.2rem,4.5vw,3.4rem)", marginTop: 12 }}>
            {data.eligible ? `${num(data.eligible)} products fit your rules` : "Nothing fits every rule yet"}
          </h2>
          <div className="tags" style={{ marginTop: 16 }}>
            {summaryTags(profile, avoidNames).map((t, i) => <span className="tag tag-line" key={`${i}-${t}`}>{t}</span>)}
          </div>
          {aiLine ? <p className="small subtle" style={{ marginTop: 12 }}>{aiLine}</p> : null}
        </div>
        <button type="button" className="btn" id="edit" onClick={onEdit}><Icon name="back" /> Edit answers</button>
      </div>
      <div className="card funnel" style={{ marginBottom: 28 }}>
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h3>From {num(data.total)} products to your shortlist</h3>
          <span className="small muted">{num(removed)} removed by your rules</span>
        </div>
        <div className="funnel-bar" aria-hidden="true">
          {data.eligible ? <span style={{ width: `${(data.eligible / data.total) * 100}%`, background: "var(--green)" }} /> : null}
          {FUNNEL.map(([k, , c]) => {
            const n = data.excluded[k];
            return n ? <span key={k} style={{ width: `${(n / data.total) * 100}%`, background: c }} title={num(n)} /> : null;
          })}
        </div>
        <div className="funnel-legend">
          {data.eligible ? (
            <span className="pass"><i style={{ background: "var(--green)" }} /><b>{num(data.eligible)}</b> eligible, ranked below</span>
          ) : null}
          {parts.map(([k, l, c]) => (
            <span key={k}><i style={{ background: c }} /><b>{num(data.excluded[k] ?? 0)}</b> {l.toLowerCase()}</span>
          ))}
        </div>
      </div>
      {data.eligible === 0 ? (
        <div className="card empty">
          <div className="icon-badge"><Icon name="filter" /></div>
          <h3>Try loosening a rule</h3>
          <p className="muted small" style={{ marginTop: 6 }}>Widen your budget, choose “Any type”, or avoid fewer ingredient groups.</p>
        </div>
      ) : null}
      <div id="result-list">
        {data.results.map((x, i) => <ResultCard key={x.product.id} r={x} i={i} />)}
      </div>
      {data.eligible > data.results.length ? (
        <div className="row" style={{ justifyContent: "center", marginTop: 28 }}>
          <button type="button" className="btn" id="more" disabled={busy} aria-busy={busy} onClick={onMore}>Show 5 more matches</button>
        </div>
      ) : null}
      <div className="notice" style={{ marginTop: 32 }}>
        <Icon name="info" />
        <span>Recommendations are for general guidance and are not a medical diagnosis.
          Patch-test new products, and see a dermatologist if your skin is painful, infected or not improving.</span>
      </div>
    </>
  );
}
