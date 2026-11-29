import { useEffect, useRef, useState } from "react";
import type { Meta } from "../../api/types";
import { Icon } from "../../components/Icon";
import { money, num } from "../../lib/format";
import { CONCERN_SHORT, FAMILY_SHORT, PRODUCTS_AVOID, PRODUCTS_SKIN } from "../../lib/labels";
import { MAX_SLIDER, type FilterState } from "./params";

interface Props {
  meta: Meta | undefined;
  state: FilterState;
  open: boolean;
  onClose: () => void;
  onChange: (patch: Partial<FilterState>) => void;
  onClear: () => void;
}

function Radio({ name, value, label, checked, count, onPick }: {
  name: string; value: string; label: string; checked: boolean; count?: number; onPick: (v: string) => void;
}) {
  return (
    <label>
      <input type="radio" name={name} value={value} checked={checked} onChange={() => onPick(value)} /> {label}
      {count !== undefined ? <span className="count">{num(count)}</span> : null}
    </label>
  );
}

function toggle(list: string[], v: string, on: boolean): string[] {
  return on ? [...list.filter((x) => x !== v), v] : list.filter((x) => x !== v);
}

export function Filters({ meta: m, state, open, onClose, onChange, onClear }: Props) {
  const committed = state.max_price ? Number(state.max_price) : MAX_SLIDER;
  const [price, setPrice] = useState(committed);
  useEffect(() => setPrice(committed), [committed]);
  const slider = useRef<HTMLInputElement>(null);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;
  // Commit on the native "change" event (slider released), while "input" only updates the label.
  useEffect(() => {
    const el = slider.current;
    if (!el) return;
    const commit = () => {
      const v = Number(el.value);
      onChangeRef.current({ max_price: v >= MAX_SLIDER ? "" : String(v), page: 1 });
    };
    el.addEventListener("change", commit);
    return () => el.removeEventListener("change", commit);
  }, []);

  return (
    <aside className={`filters${open ? " open" : ""}`} id="filters" aria-label="Filters">
      <div className="filters-mobile-head"><h2>Filters</h2>
        <button type="button" className="btn btn-ghost btn-icon" id="close-filters" aria-label="Close filters" onClick={onClose}><Icon name="x" /></button></div>
      <div><h3>Brand</h3><div className="filter-list" id="f-brand">
        {m ? Object.entries(m.brand_counts).map(([b, n]) => (
          <label key={b}>
            <input type="checkbox" name="brand" value={b} checked={state.brand.includes(b)}
              onChange={(e) => onChange({ brand: toggle(state.brand, b, e.target.checked), page: 1 })} /> {b}<span className="count">{num(n)}</span>
          </label>
        )) : null}
      </div></div>
      <div><h3>Category</h3><div className="filter-list" id="f-category">
        {m ? (
          <>
            <Radio name="category" value="" label="All categories" count={m.products} checked={state.category === ""}
              onPick={(v) => onChange({ category: v, page: 1 })} />
            {Object.entries(m.categories).map(([c, n]) => (
              <Radio key={c} name="category" value={c} label={c} count={n} checked={state.category === c}
                onPick={(v) => onChange({ category: v, page: 1 })} />
            ))}
          </>
        ) : null}
      </div></div>
      <div><h3>Concern</h3><div className="filter-list" id="f-concern">
        {m ? (
          <>
            <Radio name="concern" value="" label="Any concern" checked={state.concern === ""}
              onPick={(v) => onChange({ concern: v, page: 1 })} />
            {Object.keys(m.concerns).map((c) => (
              <Radio key={c} name="concern" value={c} label={CONCERN_SHORT[c] ?? m.concerns[c] ?? c} checked={state.concern === c}
                onPick={(v) => onChange({ concern: v, page: 1 })} />
            ))}
          </>
        ) : null}
      </div></div>
      <div><h3>Skin type</h3><div className="filter-list" id="f-skin">
        {m ? (
          <>
            <Radio name="skin_type" value="" label="Any skin type" checked={state.skin_type === ""}
              onPick={(v) => onChange({ skin_type: v, page: 1 })} />
            {Object.entries(PRODUCTS_SKIN).map(([k, l]) => (
              <Radio key={k} name="skin_type" value={k} label={l} checked={state.skin_type === k}
                onPick={(v) => onChange({ skin_type: v, page: 1 })} />
            ))}
          </>
        ) : null}
      </div></div>
      <div><h3>Max price</h3>
        <input ref={slider} type="range" id="f-price" min={100} max={MAX_SLIDER} step={50} value={price}
          aria-label="Maximum price" onChange={(e) => setPrice(Number(e.target.value))} />
        <div className="row small muted" style={{ justifyContent: "space-between", marginTop: 6 }}>
          <span>₹100</span><span>Up to <span className="range-out" id="price-out">{price >= MAX_SLIDER ? "any price" : money(price)}</span></span>
        </div>
      </div>
      <div><h3>Free from</h3><div className="filter-list" id="f-avoid">
        {PRODUCTS_AVOID.map((f) => (
          <label key={f}>
            <input type="checkbox" name="avoid" value={f} checked={state.avoid.includes(f)}
              onChange={(e) => onChange({ avoid: toggle(state.avoid, f, e.target.checked), page: 1 })} /> {FAMILY_SHORT[f]}
          </label>
        ))}
      </div>
        <p className="xs subtle" style={{ marginTop: 8 }}>Shows products with a full ingredient list that are free from your picks.</p></div>
      <button type="button" className="btn btn-sm" id="clear" onClick={onClear}>Clear all filters</button>
    </aside>
  );
}
