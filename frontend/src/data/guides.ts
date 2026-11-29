// Plain-English guides to the most common skincare actives. `key` is the canonical INCI
// name used by the API; `also` lists related ingredients counted in the same guide.
export interface Guide {
  key: string;
  name: string;
  also?: readonly string[];
  sub: string;
  concerns: readonly string[];
  suits: string;
  warn?: boolean;
  body: string;
  how: string;
}

export const GUIDES: readonly Guide[] = [
  { key: "niacinamide", name: "Niacinamide", sub: "Oil control, uneven tone and a stronger barrier",
    concerns: ["acne", "oiliness", "pores", "redness", "dark_spots"], suits: "All skin types",
    body: "Vitamin B3. One of the easiest actives to tolerate, which is why it turns up in so many serums and moisturisers.",
    how: "Usually 2–10%. Use it morning or night. If you flush or tingle, choose a lower strength." },
  { key: "salicylic acid", name: "Salicylic acid (BHA)", sub: "Clears inside pores and calms breakouts",
    concerns: ["acne", "oiliness", "pores"], suits: "Oily and combination skin",
    body: "Oil-soluble, so it works into the pore lining where blackheads and whiteheads form.",
    how: "0.5–2% in cleansers or leave-ons. Start every other day. If you are pregnant, ask a doctor about leave-on use." },
  { key: "azelaic acid", name: "Azelaic acid", also: ["potassium azeloyl diglycinate"], sub: "Bumps, redness and stubborn dark patches",
    concerns: ["acne", "redness", "dark_spots"], suits: "All skin types, including reactive skin",
    body: "One of the gentler options for redness-prone and rosacea-prone skin.",
    how: "Apply a thin layer at night and build up to daily. A mild tingle in the first weeks is common." },
  { key: "retinol", name: "Retinoids", also: ["retinal", "hydroxypinacolone retinoate", "retinyl retinoate", "adapalene"], sub: "Fine lines, texture and clogged pores",
    concerns: ["ageing", "acne", "dullness"], suits: "Normal, oily and combination skin",
    body: "Vitamin A derivatives that speed up cell turnover. Effective, and the most likely to irritate.",
    how: "Start two or three nights a week with a pea-sized amount, and wear sunscreen daily. Avoid them during pregnancy." },
  { key: "ascorbic acid", name: "Vitamin C", also: ["ascorbyl glucoside", "sodium ascorbyl phosphate", "3-o-ethyl ascorbic acid", "tetrahexyldecyl ascorbate", "magnesium ascorbyl phosphate"],
    sub: "Brightness, dark spots and antioxidant support", concerns: ["dark_spots", "dullness"], suits: "All skin types",
    body: "Pure ascorbic acid is the most studied form but can sting. Its derivatives are gentler and more stable.",
    how: "Use in the morning under sunscreen. Store away from light and heat." },
  { key: "glycolic acid", name: "AHAs", also: ["lactic acid", "mandelic acid"], sub: "Surface exfoliation for smoother, brighter skin",
    concerns: ["dullness", "pores"], suits: "Normal, oily and combination skin",
    body: "Glycolic, lactic and mandelic acids loosen dead surface cells. Lactic and mandelic are the gentlest.",
    how: "Two or three nights a week. Don't stack them with retinoids at first. They raise sun sensitivity." },
  { key: "sodium hyaluronate", name: "Hyaluronic acid", also: ["hyaluronic acid", "hydrolyzed hyaluronic acid"], sub: "Pulls water into the skin for instant hydration",
    concerns: ["dryness"], suits: "All skin types",
    body: "A humectant that holds water and plumps the surface. It doesn't exfoliate or treat breakouts.",
    how: "Apply to damp skin, then follow with a moisturiser to seal it in." },
  { key: "ceramide np", name: "Ceramides", also: ["ceramide ap", "ceramide eop", "ceramide ns", "ceramide eos"], sub: "Repairs the barrier and locks in moisture",
    concerns: ["dryness", "redness"], suits: "Dry and sensitive skin",
    body: "Lipids your skin already makes. Barrier creams combine them with cholesterol and fatty acids.",
    how: "Use morning and night as your moisturiser step. Very well tolerated." },
  { key: "centella asiatica extract", name: "Centella and panthenol", also: ["madecassoside", "panthenol"], sub: "Soothing support for stressed skin",
    concerns: ["redness"], suits: "Sensitive and all skin types",
    body: "Common in calming serums and barrier creams. They support stronger treatments rather than replacing them.",
    how: "Fine to use daily alongside stronger actives." },
  { key: "alpha-arbutin", name: "Alpha arbutin and tranexamic acid", also: ["tranexamic acid"], sub: "Targeted help for dark spots",
    concerns: ["dark_spots"], suits: "All skin types",
    body: "Both slow pigment production and are usually gentle.",
    how: "Use daily, always with sunscreen. Results take 8–12 weeks." },
  { key: "zinc oxide", name: "Mineral UV filters", also: ["titanium dioxide"], sub: "Zinc oxide and titanium dioxide",
    concerns: ["sun"], suits: "Sensitive and all skin types",
    body: "Broad protection that tends to suit reactive skin, though some formulas leave a white cast.",
    how: "Apply generously as the last morning step, and reapply every 2–3 hours outdoors." },
  { key: "parfum", name: "Fragrance and essential oils", also: ["linalool", "limonene"], sub: "The most common cause of cosmetic allergy",
    concerns: [], suits: "Best skipped by sensitive skin", warn: true,
    body: "EU rules require 26 fragrance allergens, such as linalool and limonene, to be named on the label above 0.001% in leave-on products.",
    how: "If you react to many products, try fragrance-free versions first. You can avoid fragrance in the skin analysis." },
];
