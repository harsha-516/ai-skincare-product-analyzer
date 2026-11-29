import { useState, type ReactNode } from "react";
import { sized } from "../lib/format";
import { safeUrl } from "../lib/safeUrl";

// A stylised pack shot drawn from the product's category and brand. Used when a product has no
// photo, or when its photo fails to load.
const TINTS = ["#efe3d6", "#e7ece3", "#ece3e8", "#e5e9ee", "#f1e7d9", "#e9e4dc", "#f0e0d8", "#e2e8e4"];
const PACKS = ["#c97f62", "#8a9e7f", "#b58aa0", "#7f97ad", "#d1a66b", "#a89585", "#c4806f", "#7fa092", "#d9b8a6", "#e9ddd0"];

function hash(s: string): number {
  let h = 0;
  for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return h;
}

type Shape = (c: string, cap: string) => ReactNode;
const SHAPES: Record<string, Shape> = {
  dropper: (c, cap) => (<>
    <rect x="38" y="6" width="24" height="38" rx="7" fill={cap} />
    <rect x="33" y="38" width="34" height="12" rx="3" fill={cap} opacity=".85" />
    <rect x="22" y="48" width="56" height="102" rx="16" fill={c} />
  </>),
  jar: (c, cap) => (<>
    <rect x="14" y="62" width="72" height="22" rx="7" fill={cap} />
    <rect x="10" y="80" width="80" height="62" rx="16" fill={c} />
  </>),
  pump: (c, cap) => (<>
    <rect x="44" y="8" width="12" height="20" rx="3" fill={cap} />
    <rect x="34" y="6" width="30" height="8" rx="4" fill={cap} />
    <rect x="38" y="26" width="24" height="14" rx="4" fill={cap} />
    <rect x="24" y="38" width="52" height="112" rx="18" fill={c} />
  </>),
  tube: (c, cap) => (<>
    <path d="M26 30h48l-4 106H30Z" fill={c} />
    <rect x="34" y="134" width="32" height="16" rx="4" fill={cap} />
    <rect x="26" y="26" width="48" height="8" rx="2" fill={c} opacity=".75" />
  </>),
  tall: (c, cap) => (<>
    <rect x="38" y="8" width="24" height="26" rx="6" fill={cap} />
    <rect x="26" y="32" width="48" height="118" rx="14" fill={c} />
  </>),
  small: (c, cap) => (<>
    <rect x="40" y="40" width="20" height="22" rx="5" fill={cap} />
    <rect x="34" y="60" width="32" height="88" rx="12" fill={c} />
  </>),
};
const CATEGORY_SHAPE: Record<string, string> = {
  Serum: "dropper", "Face oil": "dropper", Moisturiser: "jar", Mask: "jar", Cleanser: "pump",
  Sunscreen: "tube", "Eye care": "small", "Lip care": "small", Toner: "tall", Exfoliator: "tall",
  "Spot treatment": "small",
};

export interface VisualProduct { id: string; name: string; brand: string; category: string; image: string }

function DrawnVisual({ p, badge }: { p: VisualProduct; badge?: ReactNode }) {
  const h = hash(p.brand + p.id);
  const tint = TINTS[h % TINTS.length] ?? "#efe3d6";
  const pack = PACKS[(h >>> 3) % PACKS.length] ?? "#c97f62";
  const cap = "#2f2a26";
  const shapeName = CATEGORY_SHAPE[p.category] ?? "tall";
  const shape = (SHAPES[shapeName] ?? SHAPES.tall!)(pack, cap);
  const light = pack === "#e9ddd0";
  const initials =
    p.brand.replace(/[^A-Za-z0-9 ]/g, "").split(/\s+/).filter(Boolean).slice(0, 2)
      .map((w) => w[0]).join("").toUpperCase() || "•";
  const labelY = shapeName === "jar" ? 116 : 104;
  return (
    <div className="pvis" style={{ "--tint": tint } as React.CSSProperties}>
      {badge ? <div className="badge-corner">{badge}</div> : null}
      <svg viewBox="0 0 100 156" role="img" aria-label={`${p.category} by ${p.brand}`}>
        <ellipse cx="50" cy="152" rx="34" ry="4" fill="#000" opacity=".08" />
        {shape}
        <rect x="30" y={labelY - 16} width="40" height="30" rx="3" fill="#fff" opacity={light ? ".7" : ".9"} />
        <text x="50" y={labelY + 3} textAnchor="middle" fontFamily="Archivo, sans-serif" fontSize="10"
          fontWeight="700" fill="#2f2a26" letterSpacing=".5">{initials}</text>
        <rect x="40" y={labelY + 7} width="20" height="1.6" rx=".8" fill="#2f2a26" opacity=".35" />
      </svg>
    </div>
  );
}

/** Product photo (https only), or the drawn carton when there is none or it fails to load. */
export function ProductVisual({ product, badge, width = 480 }: {
  product: VisualProduct; badge?: ReactNode; width?: number;
}) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  const image = safeUrl(product.image);
  if (!image || failedSrc === image) return <DrawnVisual p={product} badge={badge} />;
  return (
    <div className="pvis pvis-photo">
      {badge ? <div className="badge-corner">{badge}</div> : null}
      <img src={sized(image, width)} alt={`${product.name} by ${product.brand}`} loading="lazy"
        decoding="async" onError={() => setFailedSrc(image)} />
    </div>
  );
}
