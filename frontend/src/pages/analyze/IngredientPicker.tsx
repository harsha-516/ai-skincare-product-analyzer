import { useEffect, useRef, useState, type ReactNode } from "react";
import { api } from "../../api/client";
import type { IngredientSummary } from "../../api/types";
import { Icon } from "../../components/Icon";
import { num } from "../../lib/format";
import type { Pair } from "./state";

/** Debounced ingredient typeahead with chips (legacy `picker`). */
export function IngredientPicker({ id, label, placeholder, items, onAdd, onRemove }: {
  id: string; // "avoid" | "prefer"
  label: ReactNode;
  placeholder: string;
  items: readonly Pair[];
  onAdd: (item: Pair) => void;
  onRemove: (key: string) => void;
}) {
  const [text, setText] = useState("");
  const [options, setOptions] = useState<IngredientSummary[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const closer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latest = useRef("");
  const itemsRef = useRef(items);
  itemsRef.current = items;
  const listId = `${id}-suggest`;

  useEffect(() => () => { clearTimeout(timer.current); clearTimeout(closer.current); }, []);

  const close = () => { setOpen(false); setActive(-1); };
  const add = (o: IngredientSummary) => {
    clearTimeout(timer.current);
    latest.current = "";
    setText("");
    close();
    onAdd([o.key, o.name]);
  };

  const onInput = (value: string) => {
    setText(value);
    latest.current = value.trim();
    clearTimeout(timer.current);
    const q = value.trim();
    if (q.length < 2) return close();
    timer.current = setTimeout(() => {
      api.ingredients({ q, limit: 8 }).then((r) => {
        const picked = itemsRef.current;
        const found = r.items.filter((o) => !picked.some(([k]) => k === o.key));
        if (!found.length || latest.current !== q) return close();
        setOptions(found);
        setActive(-1);
        setOpen(true);
      }).catch(() => close());
    }, 160);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open) { if (e.key === "Enter") e.preventDefault(); return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => (a + (e.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      const o = options[Math.max(0, active)];
      if (o) add(o);
    } else if (e.key === "Escape") close();
  };

  return (
    <div className="panel-section">
      <label className="field-label" htmlFor={`${id}-input`}>{label}</label>
      <div className="typeahead">
        <div className="input-icon">
          <Icon name="search" />
          <input className="input" id={`${id}-input`} autoComplete="off" placeholder={placeholder} role="combobox"
            aria-expanded={open} aria-controls={listId} aria-autocomplete="list"
            aria-activedescendant={open && active >= 0 ? `${id}-opt-${active}` : undefined}
            value={text} onChange={(e) => onInput(e.target.value)} onKeyDown={onKeyDown}
            onBlur={() => { clearTimeout(closer.current); closer.current = setTimeout(close, 120); }} />
        </div>
        <div className={`suggest${open ? "" : " hidden"}`} id={listId} role="listbox">
          {open ? options.map((o, i) => (
            <button key={o.key} type="button" role="option" id={`${id}-opt-${i}`} aria-selected={i === active}
              className={i === active ? "active" : undefined} tabIndex={-1}
              onMouseDown={(e) => { e.preventDefault(); add(o); }}>
              <span>{o.name}</span><span className="xs subtle">in {num(o.product_count)} products</span>
            </button>
          )) : null}
        </div>
      </div>
      <div className="picked">
        {items.map(([k, n]) => (
          <span className="tag tag-line" key={k}>{n}
            <button type="button" aria-label={`Remove ${n}`} onClick={() => onRemove(k)}><Icon name="x" /></button>
          </span>
        ))}
      </div>
    </div>
  );
}
