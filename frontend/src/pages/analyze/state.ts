import type { Meta, Profile } from "../../api/types";
import { FAMILY_ORDER, SENSITIVE_DEFAULT, STEPS } from "../../lib/labels";

export type Pair = readonly [string, string]; // [ingredient key, display name]

export interface Answers {
  skin: string | null;
  sens: "low" | "high";
  concerns: string[];
  category: string;
  bmin: string;
  bmax: string;
  families: string[];
  avoid: Pair[];
  prefer: Pair[];
  /** Confirmed photo findings: concern -> severity 0-1. Never saved: it belongs to the current photo. */
  scan: Record<string, number>;
}

export interface WizardState {
  step: number;
  errors: string[];
  answers: Answers;
}

export type Action =
  | { type: "go"; step: number }
  | { type: "errors"; errors: string[] }
  | { type: "skin"; value: string }
  | { type: "sens"; value: "low" | "high" }
  | { type: "concern"; value: string; on: boolean }
  | { type: "category"; value: string }
  | { type: "budget"; bmin?: string; bmax?: string }
  | { type: "family"; value: string; on: boolean }
  | { type: "addIngredient"; list: "avoid" | "prefer"; item: Pair }
  | { type: "removeIngredient"; list: "avoid" | "prefer"; key: string }
  | { type: "scan"; value: Record<string, number> }
  | { type: "applyAi"; skin?: string; acne?: boolean };

export const MAX_CONCERNS = 4;

export const initialAnswers = (): Answers => ({
  skin: null, sens: "low", concerns: [], category: "any", bmin: "0", bmax: "1000",
  families: [], avoid: [], prefer: [], scan: {},
});

const withItem = (list: string[], v: string, on: boolean): string[] =>
  on ? (list.includes(v) ? list : [...list, v]) : list.filter((x) => x !== v);

export function reducer(state: WizardState, action: Action): WizardState {
  const a = state.answers;
  const set = (patch: Partial<Answers>): WizardState => ({ ...state, answers: { ...a, ...patch } });
  switch (action.type) {
    case "go":
      return { ...state, step: action.step, errors: [] };
    case "errors":
      return { ...state, errors: action.errors };
    case "skin":
      return set({ skin: action.value });
    case "sens": {
      // Highly sensitive pre-selects the usual irritants; the user can untick them.
      const families = action.value === "high"
        ? [...a.families, ...SENSITIVE_DEFAULT.filter((f) => !a.families.includes(f))]
        : a.families;
      return set({ sens: action.value, families });
    }
    case "concern":
      if (action.on && !a.concerns.includes(action.value) && a.concerns.length >= MAX_CONCERNS) return state;
      return set({ concerns: withItem(a.concerns, action.value, action.on) });
    case "category":
      return set({ category: action.value });
    case "budget":
      return set({ bmin: action.bmin ?? a.bmin, bmax: action.bmax ?? a.bmax });
    case "family":
      return set({ families: withItem(a.families, action.value, action.on) });
    case "addIngredient": {
      const cur = a[action.list];
      const next = cur.some(([k]) => k === action.item[0]) ? cur : [...cur, action.item];
      return set({ [action.list]: next } as Partial<Answers>);
    }
    case "removeIngredient":
      return set({ [action.list]: a[action.list].filter(([k]) => k !== action.key) } as Partial<Answers>);
    case "scan":
      return set({ scan: action.value });
    case "applyAi": {
      const patch: Partial<Answers> = {};
      if (action.skin) patch.skin = action.skin;
      if (action.acne && !a.concerns.includes("acne") && a.concerns.length < MAX_CONCERNS) {
        patch.concerns = [...a.concerns, "acne"];
      }
      return set(patch);
    }
  }
}

/** The request body, with lists in the same order the page shows them (concerns by meta, families by FAMILY_ORDER). */
export function buildProfile(a: Answers, meta: Pick<Meta, "concerns">): Profile {
  const order = Object.keys(meta.concerns);
  return {
    skin_type: a.skin ?? "",
    sensitivity: a.sens,
    concerns: order.filter((c) => a.concerns.includes(c)),
    category: a.category || "any",
    budget_min: Number(a.bmin || 0),
    budget_max: Number(a.bmax || 0),
    avoid_families: FAMILY_ORDER.filter((f) => a.families.includes(f)),
    avoid_ingredients: a.avoid.map(([k]) => k),
    prefer_ingredients: a.prefer.map(([k]) => k),
    ...(Object.keys(a.scan).length ? { scan: a.scan } : {}),
  };
}

export function stepErrors(i: number, a: Answers, meta: Pick<Meta, "concerns">): string[] {
  const u = buildProfile(a, meta);
  if (i === 0 && !a.skin) return ["Choose a skin type, or pick “Not sure”."];
  if (i === 2) {
    if (a.bmin === "" || a.bmax === "") return ["Enter a minimum and maximum budget."];
    if (u.budget_min < 0 || u.budget_max < 0) return ["Budget cannot be negative."];
    if (u.budget_min > u.budget_max) return ["The minimum budget is above the maximum."];
  }
  if (i === 3) {
    const clash = u.prefer_ingredients.filter((k) => u.avoid_ingredients.includes(k));
    if (clash.length) {
      const names = clash.map((k) => a.avoid.find(([x]) => x === k)?.[1] ?? k);
      return [`${names.join(", ")} is both preferred and avoided.`];
    }
  }
  return [];
}

export const LAST_STEP = STEPS.length - 1;

// ---- sessionStorage shape (same as the legacy page)

export interface SavedAnswers {
  skin_type?: string;
  sensitivity?: string;
  concerns?: unknown;
  category?: string;
  budget_min?: unknown;
  budget_max?: unknown;
  avoid_families?: unknown;
  avoidNames?: unknown;
  preferNames?: unknown;
}

export function toSaved(a: Answers, meta: Pick<Meta, "concerns">): Record<string, unknown> {
  return { ...buildProfile({ ...a, scan: {} }, meta), skin_type: a.skin ?? undefined, avoidNames: a.avoid, preferNames: a.prefer };
}

const strings = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);
const pairs = (v: unknown): Pair[] =>
  Array.isArray(v)
    ? v.flatMap((x): Pair[] => (Array.isArray(x) && typeof x[0] === "string" && typeof x[1] === "string" ? [[x[0], x[1]]] : []))
    : [];

/** Rebuild answers from storage; values that no longer exist in the catalogue are dropped. */
export function fromSaved(s: SavedAnswers | null, meta: Pick<Meta, "concerns" | "categories">): Answers {
  const base = initialAnswers();
  if (!s || typeof s !== "object") return base;
  const skin = typeof s.skin_type === "string" ? s.skin_type : null;
  const num = (v: unknown, fb: string) => (typeof v === "number" || typeof v === "string" ? String(v) : fb);
  return {
    skin,
    sens: s.sensitivity === "high" ? "high" : "low",
    concerns: strings(s.concerns).filter((c) => c in meta.concerns).slice(0, MAX_CONCERNS),
    category: s.category && (s.category === "any" || s.category in meta.categories) ? s.category : "any",
    bmin: num(s.budget_min, base.bmin),
    bmax: num(s.budget_max, base.bmax),
    families: strings(s.avoid_families).filter((f) => FAMILY_ORDER.includes(f)),
    avoid: pairs(s.avoidNames),
    prefer: pairs(s.preferNames),
    scan: {},
  };
}
