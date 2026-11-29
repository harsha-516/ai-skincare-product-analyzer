import type { Meta, ProductSummary } from "../src/api/types";

export const META: Meta = {
  products: 500, brands: 2, ingredients: 900, token_match_rate: 0.95, built: "2026-11-05",
  price_min: 100, price_max: 3000, price_median: 449, currency: "INR", stores: { Alpha: { domain: "alpha.in" } },
  brand_counts: { Alpha: 300, Beta: 200 }, categories: { Serum: 100, Sunscreen: 50 },
  concerns: { acne: "Acne", dryness: "Dryness" }, families: { fragrance: "Fragrance" },
  concern_counts: { acne: 120, dryness: 80 },
};

export function product(id: string, over: Partial<ProductSummary> = {}): ProductSummary {
  return {
    id, name: `Product ${id}`, brand: "Alpha", category: "Serum", price: 499, mrp: null, effective_price: 499,
    discount_pct: 0, size: "30 ml", url: "", image: "", store: "alpha", in_stock: true, rating: null, reviews: 0,
    skin_types: [], families: [], completeness: "complete", has_full_list: true, ingredient_count: 10,
    key_actives: [], fragrance_free: false, ...over,
  };
}
