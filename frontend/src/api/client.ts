import type {
  HealthResponse, IngredientDetail, IngredientsQuery, IngredientsResponse, Meta, ProductDetail,
  ProductsQuery, ProductsResponse, ProfileInput, RecommendResponse,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;
  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : "Request failed");
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  // JSON boundary: the body is untyped until checked below.
  const body: unknown = await r.json().catch(() => null);
  if (!r.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : r.statusText;
    throw new ApiError(r.status, detail);
  }
  return body as T;
}

type QueryValue = string | number | undefined | null | readonly string[];
function qs(o: object): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(o) as [string, QueryValue][]) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) (v as readonly string[]).forEach((x) => p.append(k, x));
    else p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  meta: () => request<Meta>("/meta"),
  products: (o: ProductsQuery = {}) => request<ProductsResponse>(`/products${qs(o)}`),
  product: (id: string) => request<ProductDetail>(`/products/${encodeURIComponent(id)}`),
  ingredients: (o: IngredientsQuery = {}) => request<IngredientsResponse>(`/ingredients${qs(o)}`),
  ingredient: (key: string) => request<IngredientDetail>(`/ingredients/${encodeURIComponent(key)}`),
  recommend: (profile: ProfileInput) =>
    request<RecommendResponse>("/recommend", { method: "POST", body: JSON.stringify(profile) }),
};

/** Error messages the 422 body carries (profile validation). */
export function validationErrors(err: unknown): string[] {
  if (err instanceof ApiError && err.detail && typeof err.detail === "object" && "errors" in err.detail) {
    const e = (err.detail as { errors?: unknown }).errors;
    if (Array.isArray(e)) return e.map(String);
  }
  return [];
}
