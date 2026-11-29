import { CONCERN_SHORT, FAMILY_SHORT, PRODUCTS_SKIN } from "../../lib/labels";

export const SORTS = ["featured", "price_asc", "price_desc", "discount", "relevance"] as const;
export type Sort = (typeof SORTS)[number];

export interface FilterState {
  q: string;
  category: string;
  concern: string;
  skin_type: string;
  max_price: string;
  brand: string[];
  avoid: string[];
  sort: Sort;
  page: number;
}

export const MAX_SLIDER = 3000;

const has = (o: object, k: string): boolean => Object.prototype.hasOwnProperty.call(o, k);

/** URL query -> state. Unknown concern / skin_type / avoid values (hand-edited or old links) are dropped. */
export function parseParams(p: URLSearchParams): FilterState {
  const sort = p.get("sort") ?? "featured";
  const concern = p.get("concern") ?? "";
  const skin = p.get("skin_type") ?? "";
  const price = Number(p.get("max_price"));
  return {
    q: p.get("q") ?? "",
    category: p.get("category") ?? "",
    concern: has(CONCERN_SHORT, concern) ? concern : "",
    skin_type: has(PRODUCTS_SKIN, skin) ? skin : "",
    max_price: price > 0 ? String(price) : "",
    brand: p.getAll("brand"),
    avoid: p.getAll("avoid").filter((f) => has(FAMILY_SHORT, f)),
    sort: (SORTS as readonly string[]).includes(sort) ? (sort as Sort) : "featured",
    page: Math.max(1, Math.floor(Number(p.get("page"))) || 1),
  };
}

/** State -> URL query (defaults omitted), same param names as the legacy page. */
export function buildParams(s: FilterState): URLSearchParams {
  const u = new URLSearchParams();
  if (s.q) u.set("q", s.q);
  if (s.category) u.set("category", s.category);
  if (s.concern) u.set("concern", s.concern);
  if (s.skin_type) u.set("skin_type", s.skin_type);
  if (s.max_price) u.set("max_price", s.max_price);
  s.brand.forEach((b) => u.append("brand", b));
  s.avoid.forEach((f) => u.append("avoid", f));
  if (s.sort !== "featured") u.set("sort", s.sort);
  if (s.page !== 1) u.set("page", String(s.page));
  return u;
}
