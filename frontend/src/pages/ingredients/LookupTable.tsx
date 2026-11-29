import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { ErrorState } from "../../components/ErrorState";
import { FamilyTag } from "../../components/FamilyTag";
import { Icon } from "../../components/Icon";
import { useMeta } from "../../hooks/useMeta";
import { num } from "../../lib/format";
import { FAMILY_SHORT, INGREDIENTS_LIMIT } from "../../lib/labels";
import { Meter } from "./Meter";

/** Searchable, flag-filtered ingredient table with "Show more" paging. */
export function LookupTable() {
  const meta = useMeta();
  const [input, setInput] = useState("");
  const [q, setQ] = useState("");
  const [family, setFamily] = useState("");

  useEffect(() => {
    const t = setTimeout(() => setQ(input.trim()), 180);
    return () => clearTimeout(t);
  }, [input]);

  const query = useInfiniteQuery({
    queryKey: ["ingredients", q, family],
    initialPageParam: 0,
    queryFn: ({ pageParam }) => api.ingredients({ q, family, limit: INGREDIENTS_LIMIT, offset: pageParam }),
    getNextPageParam: (last, all) => {
      const loaded = all.reduce((n, p) => n + p.items.length, 0);
      return loaded < last.total && last.items.length > 0 ? loaded : undefined;
    },
    placeholderData: keepPreviousData,
  });

  const items = query.data?.pages.flatMap((p) => p.items) ?? [];
  const total = query.data?.pages[query.data.pages.length - 1]?.total ?? 0;

  return (
    <section style={{ paddingBottom: 24 }}>
      <div className="section-head" style={{ marginBottom: 22 }}>
        <div>
          <h2>Look up any ingredient</h2>
          <p className="muted small" style={{ marginTop: 8 }}>
            Functions come from the EU CosIng database. Flags come from CureSkin's dermatologist-reviewed dataset.
          </p>
        </div>
      </div>
      <div className="toolbar">
        <label className="input-icon">
          <span className="sr-only">Search ingredients</span>
          <Icon name="search" />
          <input className="input" type="search" placeholder="Search, e.g. linalool, dimethicone, centella"
            autoComplete="off" value={input} onChange={(e) => setInput(e.target.value)} />
        </label>
        <label className="sr-only" htmlFor="family">Flag</label>
        <select className="select" id="family" value={family} onChange={(e) => setFamily(e.target.value)}>
          <option value="">All ingredients</option>
          {Object.keys(meta.data?.families ?? {}).map((f) => (
            <option key={f} value={f}>Flagged:{FAMILY_SHORT[f] ?? f}</option>
          ))}
        </select>
      </div>
      <div className="table-card"><div className="table-scroll">
        <table className="ing-table">
          <thead>
            <tr>
              <th>Ingredient</th><th>What it does</th><th>Flags</th><th>Pore-clogging</th>
              <th style={{ textAlign: "right" }}>Products</th>
            </tr>
          </thead>
          <tbody>
            {query.isError ? (
              <tr><td colSpan={5}><ErrorState error={query.error} /></td></tr>
            ) : query.isSuccess && items.length === 0 ? (
              <tr><td colSpan={5} className="empty">No ingredient matches your search.</td></tr>
            ) : items.map((i) => (
              <tr key={i.key}>
                <td>
                  <Link to={`/ingredients/${encodeURIComponent(i.key)}`}><b>{i.name}</b></Link>
                  {i.eu_restriction ? <div className="xs subtle">EU restricted, Annex {i.eu_restriction}</div> : null}
                </td>
                <td className="small muted">{i.cureskin_function || i.function || "—"}</td>
                <td>
                  <div className="tags">
                    {i.families.length ? i.families.map((f) => <FamilyTag key={f} family={f} />) : <span className="subtle small">—</span>}
                  </div>
                </td>
                <td><Meter value={i.comedogenic} /></td>
                <td style={{ textAlign: "right" }}>
                  <Link className="link small" to={`/products?q=${encodeURIComponent(i.name)}`}>{num(i.product_count)}</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div></div>
      <div className="row" style={{ justifyContent: "space-between", marginTop: 16 }}>
        <p className="small muted" aria-live="polite">
          {query.isSuccess ? `Showing ${num(Math.min(items.length, total))} of ${num(total)}` : ""}
        </p>
        <button type="button" className={`btn btn-sm${query.hasNextPage ? "" : " hidden"}`}
          disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
          Show more
        </button>
      </div>
    </section>
  );
}
