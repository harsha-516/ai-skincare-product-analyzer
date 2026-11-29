/** Indian rupees, rounded, en-IN grouping: ₹1,299 */
export const money = (v: number | string): string =>
  `₹${Math.round(Number(v)).toLocaleString("en-IN")}`;

/** Plain number with thousands separators: 1,829 */
export const num = (v: number | string): string => Number(v).toLocaleString("en-US");

/** Shopify CDN images accept a width parameter, so cards never download full-size photos. */
export const sized = (src: string, w: number): string =>
  src ? `${src}${src.includes("?") ? "&" : "?"}width=${w}` : "";
