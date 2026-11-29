import type { ShopLink } from "../api/types";
import { money } from "../lib/format";
import { safeUrl } from "../lib/safeUrl";
import { Icon } from "./Icon";

/** Where to buy: the exact page on the brand's store, plus searches on the big marketplaces. */
export function ShopLinks({ product, compact = false }: {
  product: { brand: string; price: number; shop_links?: ShopLink[] }; compact?: boolean;
}) {
  const links = product.shop_links ?? [];
  const official = links.find((l) => l.exact);
  const officialUrl = safeUrl(official?.url);
  const others = links.filter((l) => !l.exact && safeUrl(l.url));
  return (
    <div className="shop">
      {official && officialUrl ? (
        <a className={`btn btn-primary${compact ? " btn-sm" : ""}`} href={officialUrl} target="_blank" rel="noopener noreferrer">
          Buy on {product.brand} for {money(product.price)} <Icon name="external" />
        </a>
      ) : null}
      {others.length ? (
        <div className="compare">
          <span className="xs subtle">Compare on</span>
          {others.map((l) => (
            <a key={l.store} className="store-chip" href={safeUrl(l.url)} target="_blank" rel="noopener noreferrer"
              title={`Search ${l.label} for this product`}>{l.label}</a>
          ))}
        </div>
      ) : null}
    </div>
  );
}
