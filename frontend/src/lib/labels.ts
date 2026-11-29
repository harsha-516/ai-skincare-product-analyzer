// Constant maps and copy ported verbatim from the legacy ui.js, analyze.js, home.js, product.js,
// products.js and ingredient.js. Keep the strings unchanged.

export const CONCERN_ICON: Record<string, string> = {
  acne: "target", oiliness: "drop", pores: "grid", dryness: "wave", redness: "heart",
  dark_spots: "circle", dullness: "sparkle", ageing: "layers", dark_circles: "moon", sun: "sun",
};

export const CONCERN_SHORT: Record<string, string> = {
  acne: "Breakouts", oiliness: "Oiliness", pores: "Visible pores", dryness: "Dryness",
  redness: "Redness", dark_spots: "Dark spots", dullness: "Dullness", ageing: "Fine lines",
  dark_circles: "Dark circles", sun: "Sun protection",
};

export const FAMILY_SHORT: Record<string, string> = {
  fragrance: "Fragrance", fragrance_allergens: "Fragrance allergens", essential_oils: "Essential oils",
  drying_alcohol: "Drying alcohol", sulfates: "Sulfates", parabens: "Parabens", silicones: "Silicones",
  comedogenic: "Pore-clogging", fungal_acne: "Fungal-acne triggers", pregnancy_caution: "Pregnancy caution",
  chemical_filters: "Chemical UV filters", strong_actives: "Strong actives",
};

/** Families shown in amber (cautions); the rest are neutral line tags. */
export const WARN_FAMILIES: ReadonlySet<string> = new Set([
  "fragrance", "fragrance_allergens", "drying_alcohol", "essential_oils", "pregnancy_caution",
]);

// ---- analyze.js
export const STEPS: readonly (readonly [string, string])[] = [
  ["Your skin", "Type and sensitivity"], ["Concerns", "Up to four"], ["Product & budget", "Type and price"],
  ["Ingredients", "Avoid and prefer"], ["AI skin scan", "Optional"],
];
export const SKIN: readonly (readonly [string, string, string])[] = [
  ["oily", "Oily", "Shiny by midday, visible pores"], ["dry", "Dry", "Tight, flaky or rough"],
  ["combination", "Combination", "Oily T-zone, drier cheeks"], ["normal", "Normal", "Comfortable, rarely shiny"],
  ["unsure", "Not sure", "We'll match on your other answers"],
];
export const SENS: readonly (readonly [string, string, string])[] = [
  ["low", "Rarely reacts", "Most products feel fine"],
  ["high", "Highly sensitive", "Stings, redness or rashes are common"],
];
export const CONCERN_DESC: Record<string, string> = {
  acne: "Spots, blackheads, clogged pores", oiliness: "Shine and excess sebum", pores: "Enlarged or visible pores",
  dryness: "Tightness, flaking, dehydration", redness: "Flushing, irritation, reactivity",
  dark_spots: "Marks, pigmentation, uneven tone", dullness: "Rough texture, lack of glow",
  ageing: "Fine lines, loss of firmness", dark_circles: "Under-eye shadows, puffiness", sun: "Daily UV protection",
};
export const FAMILY_ORDER: readonly string[] = [
  "fragrance", "essential_oils", "drying_alcohol", "fragrance_allergens", "sulfates", "parabens",
  "silicones", "comedogenic", "fungal_acne", "pregnancy_caution", "chemical_filters", "strong_actives",
];
export const ANY_PRICE = 100000;
export const PRESETS: readonly (readonly [string, number, number])[] = [
  ["Under ₹500", 0, 500], ["₹500 – ₹1,000", 500, 1000], ["₹1,000 – ₹2,000", 1000, 2000], ["Any price", 0, ANY_PRICE],
];
export const SENSITIVE_DEFAULT: readonly string[] = ["fragrance", "essential_oils", "drying_alcohol"];
export const SKIN_LABELS: readonly string[] = ["dry", "normal", "oily"];
export const PART: Record<string, readonly [string, string]> = {
  c: ["Concern match", "35%"], i: ["Preferred ingredients", "25%"],
  k: ["Skin-type fit", "20%"], b: ["Budget fit", "20%"],
};
export const FUNNEL: readonly (readonly [string, string, string])[] = [
  ["category", "Other categories", "#c9d4cf"], ["budget", "Outside budget", "#7f9592"],
  ["restricted", "Contain something you avoid", "#b42318"], ["incomplete", "Full ingredient list unavailable", "#e0a100"],
];

// ---- home.js
export const TILE_TINTS: readonly string[] = ["#f6e9e2", "#e9eee5", "#efe6ee", "#e5ebf1", "#f5ecd9"];
export const RED_FLAGS: ReadonlySet<string> = new Set(["pregnancy_caution", "strong_actives"]);
export const FAV_CATS: readonly string[] = ["Serum", "Sunscreen", "Moisturiser", "Cleanser"];
/** The sample profile shown in the hero card, answered live by /api/recommend. */
export const SAMPLE_PROFILE = {
  skin_type: "oily", sensitivity: "high" as const, concerns: ["acne", "dark_spots"], category: "Serum",
  budget_min: 0, budget_max: 800, avoid_families: ["fragrance", "essential_oils", "drying_alcohol"], limit: 1,
};

// ---- product.js
export const FLAG_NOTE: Record<string, string> = {
  fragrance: "Added fragrance is one of the most common causes of skin reactions.",
  fragrance_allergens: "Contains fragrance allergens that EU rules require to be named on the label.",
  essential_oils: "Essential oils can irritate reactive skin.",
  drying_alcohol: "Drying alcohols can leave dry or sensitive skin tight.",
  comedogenic: "Contains an ingredient rated 3 or more on the pore-clogging scale.",
  fungal_acne: "Contains ingredients that can feed Malassezia, linked to fungal acne.",
  pregnancy_caution: "Contains an ingredient flagged for caution during pregnancy. Ask your doctor.",
  strong_actives: "Contains a strong active. Introduce it slowly and patch-test first.",
  sulfates: "Contains sulfate surfactants, which can be stripping.",
  parabens: "Contains parabens.",
  silicones: "Contains silicones.",
  chemical_filters: "Uses chemical (organic) UV filters.",
};
export const LIST_QUALITY: Record<string, string> = {
  complete: "Full list", partial: "Full list", actives: "Key actives", missing: "On pack",
};

// ---- products.js
export const PRODUCTS_PAGE_SIZE = 24;
export const PRODUCTS_SKIN: Record<string, string> = {
  oily: "Oily", dry: "Dry", combination: "Combination", normal: "Normal",
};
export const PRODUCTS_AVOID: readonly string[] = [
  "fragrance", "essential_oils", "drying_alcohol", "sulfates", "parabens", "silicones", "comedogenic", "fungal_acne",
];

// ---- ingredient.js / ingredients.js
export const COMEDO: readonly string[] = [
  "Won't clog pores", "Very unlikely to clog pores", "Unlikely to clog pores", "May clog pores for some",
  "Likely to clog pores", "Very likely to clog pores",
];
export const INGREDIENT_FILTERS: readonly string[] = ["all", "acne", "dark_spots", "dryness", "redness", "ageing"];
export const INGREDIENTS_LIMIT = 30;
