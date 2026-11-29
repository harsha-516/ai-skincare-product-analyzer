import type { ProductConcern } from "../../api/types";
import { Icon } from "../../components/Icon";
import { CONCERN_ICON, CONCERN_SHORT } from "../../lib/labels";

/** "Matched to concerns by its ingredients": one bar per concern, full bar = targeted active. */
export function ConcernBars({ concerns, description }: { concerns: ProductConcern[]; description: string }) {
  return (
    <section className="section" style={{ padding: "24px 0 48px" }}>
      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <div>
          <h2>Matched to concerns by its ingredients</h2>
          <p className="muted" style={{ marginTop: 12, maxWidth: 440 }}>
            A full bar means a targeted active (for example niacinamide or salicylic acid). A half bar means a supporting ingredient such as glycerin or aloe.
          </p>
          {description ? (
            <p className="small muted" style={{ marginTop: 16, maxWidth: 460 }}>
              {description.slice(0, 320)}{description.length > 320 ? "…" : ""}
            </p>
          ) : null}
        </div>
        <div className="card">
          {concerns.map((c) => (
            <div key={c.concern} className="concern-row">
              <span className="row" style={{ gap: 10 }}>
                <span className="icon-badge" style={{ width: 32, height: 32, borderRadius: 9 }}>
                  <Icon name={CONCERN_ICON[c.concern] ?? "dot"} />
                </span>
                {CONCERN_SHORT[c.concern] || c.label}
              </span>
              <div className="bar">
                <i style={{ width: `${c.strength * 100}%`, background: c.strength === 1 ? "var(--clay)" : "var(--line-2)" }} />
              </div>
              <span className="small muted">{c.evidence.slice(0, 2).join(", ")}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
