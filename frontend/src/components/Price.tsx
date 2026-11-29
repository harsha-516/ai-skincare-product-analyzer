import { money } from "../lib/format";
import { Icon } from "./Icon";

/** Price with MRP strike-through and % off (legacy priceHTML). Renders two sibling spans. */
export function Price({ price, mrp, discountPct }: { price: number; mrp: number | null; discountPct: number }) {
  return (
    <>
      <span className="price">{money(price)}{mrp ? <s>{money(mrp)}</s> : null}</span>
      {discountPct ? <span className="off">{discountPct}% off</span> : null}
    </>
  );
}

export function Stars({ rating }: { rating: number | null }) {
  if (rating == null) return null;
  return <span className="rating"><Icon name="star" /><b>{rating.toFixed(1)}</b></span>;
}
