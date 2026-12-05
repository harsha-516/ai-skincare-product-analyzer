// Types for every response of backend/app/main.py. Keep in sync with the handlers there.

export interface KeyActive { ingredient: string; concerns: string[] }

export interface ShopLink {
  store: "official" | "amazon" | "flipkart" | "nykaa" | "myntra" | "meesho" | "purplle";
  label: string;
  url: string; // may be "" for the official link when the brand URL is not https
  exact: boolean;
}

export interface Variant { title: string; price: number; [k: string]: unknown }

/** GET /api/products items, and nested in product detail / recommendations. */
export interface ProductSummary {
  id: string;
  name: string;
  brand: string;
  category: string;
  price: number;
  mrp: number | null;
  effective_price: number;
  discount_pct: number;
  size: string;
  url: string; // https only, or ""
  image: string; // https only, or ""
  store: string;
  in_stock: boolean;
  rating: number | null;
  reviews: number;
  skin_types: string[];
  families: string[];
  completeness: "complete" | "partial" | "actives" | "missing";
  has_full_list: boolean;
  ingredient_count: number;
  key_actives: KeyActive[];
  fragrance_free: boolean;
  /** Present on recommendation results and the detail endpoint only. */
  shop_links?: ShopLink[];
}

export interface ProductsResponse {
  total: number;
  page: number;
  page_size: number;
  corrected_to: string | null;
  items: ProductSummary[];
}

export interface IngredientSummary {
  key: string;
  name: string;
  function: string;
  cureskin_function: string;
  eu_restriction: string;
  comedogenic: number | null;
  families: string[];
  concerns: Record<string, number>;
  product_count: number;
}

export interface IngredientsResponse { total: number; items: IngredientSummary[] }

export interface IngredientDetail extends IngredientSummary {
  family_labels: Record<string, string>;
  top_products: ProductSummary[];
}

export interface ProductConcern {
  concern: string;
  label: string;
  strength: number;
  evidence: string[];
}

export interface SimilarProduct extends ProductSummary { similarity: number }

export interface ProductDetail extends ProductSummary {
  claims: string[];
  unmatched_count: number;
  description: string;
  variants: Variant[];
  shop_links: ShopLink[];
  concerns: ProductConcern[];
  ingredients: IngredientSummary[];
  similar: SimilarProduct[];
}

export interface StoreInfo { fetched?: string; [k: string]: unknown }

export interface Meta {
  products: number;
  brands: number;
  ingredients: number;
  token_match_rate: number;
  built: string;
  price_min: number;
  price_max: number;
  price_median: number | null;
  currency: "INR";
  stores: Record<string, StoreInfo>;
  brand_counts: Record<string, number>;
  categories: Record<string, number>;
  concerns: Record<string, string>;
  families: Record<string, string>;
  concern_counts: Record<string, number>;
}

export interface ProductsQuery {
  q?: string;
  category?: string;
  max_price?: number;
  concern?: string;
  skin_type?: string;
  brand?: string[];
  avoid?: string[];
  sort?: "featured" | "price_asc" | "price_desc" | "discount" | "relevance";
  page?: number;
  page_size?: number;
}

export interface IngredientsQuery {
  q?: string;
  family?: string;
  concern?: string;
  limit?: number;
  offset?: number;
}

/** POST /api/recommend body (ProfileIn). */
export interface Profile {
  skin_type: string;
  sensitivity: "low" | "high";
  concerns: string[];
  category: string;
  budget_min: number;
  budget_max: number;
  avoid_families: string[];
  avoid_ingredients: string[];
  prefer_ingredients: string[];
  /** Confirmed photo findings: concern -> severity 0-1. */
  scan?: Record<string, number>;
  limit?: number;
}

/** Sample profile shape used by the home preview (optional lists omitted). */
export type ProfileInput = Omit<Profile, "avoid_ingredients" | "prefer_ingredients"> &
  Partial<Pick<Profile, "avoid_ingredients" | "prefer_ingredients">>;

export interface Recommendation {
  product: ProductSummary & { shop_links: ShopLink[] };
  score: number;
  parts: { c?: number; i?: number; k?: number; b?: number };
  reasons: string[];
  warnings: string[];
}

export interface RecommendResponse {
  total: number;
  eligible: number;
  excluded: { category: number; budget: number; restricted: number; incomplete: number; [k: string]: number };
  results: Recommendation[];
}

export interface HealthResponse { status: "ok"; products: number }

/** FastAPI error body: detail is a string, or { errors: string[] } for 422 from /api/recommend. */
export type ApiDetail = string | { errors?: string[] } | unknown;
