import { useQueries } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { Icon } from "../../components/Icon";
import { GUIDES } from "../../data/guides";
import { num } from "../../lib/format";
import { CONCERN_ICON, CONCERN_SHORT, INGREDIENT_FILTERS } from "../../lib/labels";

/** Key-actives guide cards with concern filter chips. Product counts load per guide, failures count as 0. */
export function GuideCards() {
  const [filter, setFilter] = useState("all");
  const counts = useQueries({
    queries: GUIDES.map((g) => ({
      queryKey: ["ingredient-count", g.key],
      queryFn: async () => {
        try { return (await api.ingredient(g.key)).product_count; } catch { return 0; }
      },
      staleTime: Infinity,
    })),
  });
  const countOf = new Map(GUIDES.map((g, i) => [g.key, counts[i]?.data] as const));
  const list = GUIDES.filter((g) => filter === "all" || g.concerns.includes(filter));
  return (
    <section style={{ paddingBottom: 56 }}>
      <div className="section-head" style={{ marginBottom: 22 }}>
        <h2>Key actives</h2>
        <div className="row" role="group" aria-label="Filter key actives by concern">
          {INGREDIENT_FILTERS.map((f) => (
            <button key={f} type="button" className="chip" aria-pressed={f === filter} onClick={() => setFilter(f)}>
              {f === "all" ? "All" : CONCERN_SHORT[f]}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-3">
        {list.map((g) => {
          const count = countOf.get(g.key);
          const first = g.concerns[0];
          return (
            <article key={g.key} className="card stack" style={{ "--gap": "12px" } as React.CSSProperties}>
              <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
                <div className="icon-badge" style={g.warn ? { background: "var(--amber-50)", color: "var(--amber)" } : undefined}>
                  <Icon name={g.warn ? "alert" : (first ? CONCERN_ICON[first] : undefined) ?? "flask"} />
                </div>
                {count !== undefined ? <span className="xs subtle">in {num(count)} products</span> : null}
              </div>
              <div>
                <h3 style={{ fontSize: "1.12rem" }}>{g.name}</h3>
                <p className="small muted" style={{ marginTop: 2 }}>{g.sub}</p>
              </div>
              <div className="tags">
                {g.concerns.map((c) => <span key={c} className="tag">{CONCERN_SHORT[c]}</span>)}
                {g.warn ? <span className="tag tag-amber">Common irritant</span> : null}
              </div>
              <p className="small"><b>Suits:</b> <span className="muted">{g.suits}</span></p>
              <p className="small muted">{g.body}</p>
              <p className="small muted">{g.how}</p>
              <Link className="link small" to={`/ingredients/${encodeURIComponent(g.key)}`}>
                Products with {(g.name.split(" (")[0] ?? g.name).toLowerCase()} <Icon name="arrow" />
              </Link>
            </article>
          );
        })}
      </div>
    </section>
  );
}
