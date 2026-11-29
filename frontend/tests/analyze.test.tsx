import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Meta, RecommendResponse } from "../src/api/types";
import { ToastProvider } from "../src/components/Toast";
import { AI_KEY, ANSWERS_KEY } from "../src/lib/storage";
import Analyze from "../src/pages/Analyze";

const mocks = vi.hoisted(() => ({
  meta: vi.fn(),
  recommend: vi.fn(),
  ingredients: vi.fn(),
  loadImage: vi.fn(),
  checkPhoto: vi.fn(),
  analyseSkin: vi.fn(),
  preload: vi.fn(),
}));

vi.mock("../src/api/client", async (orig) => {
  const real = await orig<typeof import("../src/api/client")>();
  return { ...real, api: { ...real.api, meta: mocks.meta, recommend: mocks.recommend, ingredients: mocks.ingredients } };
});
vi.mock("../src/ai/imageCheck", async (orig) => {
  const real = await orig<typeof import("../src/ai/imageCheck")>();
  return { ...real, loadImage: mocks.loadImage, checkPhoto: mocks.checkPhoto };
});
vi.mock("../src/ai/skinModel", async (orig) => {
  const real = await orig<typeof import("../src/ai/skinModel")>();
  return { ...real, analyseSkin: mocks.analyseSkin, preload: mocks.preload };
});

const { ApiError } = await import("../src/api/client");

const META = {
  products: 500, brands: 11, ingredients: 100, token_match_rate: 0.95, built: "x", price_min: 1, price_max: 9,
  price_median: 5, currency: "INR", stores: {}, brand_counts: {}, concern_counts: {},
  categories: { Serum: 120, Sunscreen: 80 },
  concerns: {
    acne: "Acne", oiliness: "Oil", pores: "Pores", dryness: "Dry", redness: "Red", dark_spots: "Spots",
  },
  families: {
    fragrance: "Added fragrance", essential_oils: "Essential oils", drying_alcohol: "Drying alcohols",
    sulfates: "Sulfates",
  },
} as unknown as Meta;

const PRODUCT = {
  id: "p1", name: "Niacinamide Serum", brand: "Acme", category: "Serum", price: 499, mrp: 599, effective_price: 499,
  discount_pct: 17, size: "30 ml", url: "", image: "", store: "acme", in_stock: true, rating: null, reviews: 0,
  skin_types: [], families: [], completeness: "complete" as const, has_full_list: true, ingredient_count: 10,
  key_actives: [], fragrance_free: true, shop_links: [],
};
const RESPONSE: RecommendResponse = {
  total: 500, eligible: 12,
  excluded: { category: 300, budget: 100, restricted: 60, incomplete: 28 },
  results: [{
    product: PRODUCT, score: 0.81, parts: { c: 0.9, i: 0.5, k: 0.8, b: 1 },
    reasons: ["Targets breakouts with niacinamide"], warnings: ["Contains a strong active"],
  }],
};

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter><Analyze /></MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

const user = () => userEvent.setup();
const next = () => screen.getByRole("button", { name: /^(Continue|See my results)/ });
async function continueTo(u: ReturnType<typeof user>, steps: number) {
  for (let i = 0; i < steps; i++) await u.click(next());
}
const alertText = () => screen.getByRole("alert", { hidden: true, name: "" }).textContent ?? "";

function fakePhoto(opts: { usable?: boolean } = {}) {
  const canvas = document.createElement("canvas");
  return {
    canvas, usable: opts.usable ?? true, faceError: null, faceBox: null, faceCanvas: opts.usable === false ? null : document.createElement("canvas"),
    checks: [{ id: "size", ok: true, label: "Good resolution" }, { id: "face", ok: true, label: "Face detected" }],
  };
}
const ACNE_HIGH = { skinType: null, acne: { label: "Moderate acne", level: 2, present: true, score: 0.95, all: [] } };
const file = (name: string) => new File(["x"], name, { type: "image/png" });

beforeEach(() => {
  sessionStorage.clear();
  window.scrollTo = vi.fn();
  mocks.meta.mockResolvedValue(META);
  mocks.recommend.mockResolvedValue(RESPONSE);
  mocks.ingredients.mockResolvedValue({ total: 1, items: [{ key: "linalool", name: "Linalool", product_count: 7 }] });
  mocks.loadImage.mockResolvedValue({});
  mocks.checkPhoto.mockImplementation(() => Promise.resolve(fakePhoto()));
  mocks.preload.mockResolvedValue([null, null]);
  mocks.analyseSkin.mockResolvedValue(ACNE_HIGH);
});
afterEach(() => { cleanup(); vi.clearAllMocks(); });

describe("wizard validation", () => {
  it("needs a skin type before step 2", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(next());
    expect(alertText()).toBe("Choose a skin type, or pick “Not sure”.");
    await u.click(screen.getByRole("radio", { name: /Not sure/ }));
    await u.click(next());
    expect(alertText()).toBe("");
    expect(screen.getByText("Step 2 of 5").closest(".panel")).toHaveClass("active");
  });

  it("checks the budget on step 3", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(screen.getByRole("radio", { name: /^Oily/ }));
    await continueTo(u, 2);
    const min = document.getElementById("bmin") as HTMLInputElement;
    const max = document.getElementById("bmax") as HTMLInputElement;
    await u.clear(min); await u.type(min, "900"); await u.clear(max); await u.type(max, "100");
    await u.click(next());
    expect(alertText()).toBe("The minimum budget is above the maximum.");
    await u.clear(max);
    await u.click(next());
    expect(alertText()).toBe("Enter a minimum and maximum budget.");
    await u.click(screen.getByRole("button", { name: "Any price" }));
    expect(max.value).toBe("100000");
    expect(min.value).toBe("0");
    await u.click(next());
    expect(alertText()).toBe("");
  });

  it("blocks stepper jumps past an invalid step", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(screen.getByRole("button", { name: /AI skin scan/ }));
    expect(alertText()).toBe("Choose a skin type, or pick “Not sure”.");
    expect(screen.getByText("Step 1 of 5").closest(".panel")).toHaveClass("active");
  });

  it("caps concerns at four and counts them", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    for (const name of ["Breakouts", "Oiliness", "Visible pores", "Dryness"]) {
      await u.click(screen.getByRole("checkbox", { name: new RegExp(name) }));
    }
    expect(screen.getByText("4 of 4 selected")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Redness/ })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: /Dryness/ })).toBeEnabled();
    await u.click(screen.getByRole("checkbox", { name: /Dryness/ }));
    expect(screen.getByText("3 of 4 selected")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Redness/ })).toBeEnabled();
  });

  it("pre-selects fragrance, essential oils and drying alcohol for high sensitivity, and lets the user untick", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    expect(screen.getByRole("checkbox", { name: /^Fragrance Added/ })).not.toBeChecked();
    await u.click(screen.getByRole("radio", { name: /Highly sensitive/ }));
    for (const n of [/^Essential oils/, /^Drying alcohol/]) expect(screen.getByRole("checkbox", { name: n })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /^Fragrance Added/ })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /Sulfates/ })).not.toBeChecked();
    expect(screen.getByText("Fragrance, essential oils and drying alcohols will be avoided")).toBeInTheDocument();
    await u.click(screen.getByRole("checkbox", { name: /Essential oils/ }));
    expect(screen.getByRole("checkbox", { name: /Essential oils/ })).not.toBeChecked();
  });

  it("reports an ingredient that is both preferred and avoided", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(screen.getByRole("radio", { name: /^Oily/ }));
    await continueTo(u, 3);
    for (const id of ["avoid-input", "prefer-input"]) {
      await u.type(document.getElementById(id) as HTMLInputElement, "lina");
      await u.click(await screen.findByRole("option", { name: /Linalool/ }));
    }
    expect(document.getElementById("avoid-input")).toHaveAttribute("aria-expanded", "false");
    await u.click(next());
    expect(alertText()).toBe("Linalool is both preferred and avoided.");
  });

  it("selects a suggestion with the keyboard", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(screen.getByRole("radio", { name: /^Oily/ }));
    await continueTo(u, 3);
    const input = document.getElementById("avoid-input") as HTMLInputElement;
    await u.type(input, "lina");
    await screen.findByRole("option", { name: /Linalool/ });
    expect(input).toHaveAttribute("aria-expanded", "true");
    await u.keyboard("{ArrowDown}{Enter}");
    expect(screen.getByRole("button", { name: "Remove Linalool" })).toBeInTheDocument();
    expect(input.value).toBe("");
  });
});

describe("saved answers", () => {
  it("restores answers from sessionStorage", async () => {
    sessionStorage.setItem(ANSWERS_KEY, JSON.stringify({
      skin_type: "dry", sensitivity: "high", concerns: ["acne", "redness", "gone"], category: "Serum",
      budget_min: 100, budget_max: 700, avoid_families: ["fragrance", "sulfates"],
      avoid_ingredients: ["linalool"], prefer_ingredients: [], avoidNames: [["linalool", "Linalool"]], preferNames: [],
    }));
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    expect(screen.getByRole("radio", { name: /^Dry/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /Highly sensitive/ })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /Breakouts/ })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /Redness/ })).toBeChecked();
    expect(screen.getByText("2 of 4 selected")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /Serum/ })).toBeChecked();
    expect((document.getElementById("bmin") as HTMLInputElement).value).toBe("100");
    expect((document.getElementById("bmax") as HTMLInputElement).value).toBe("700");
    expect(screen.getByRole("checkbox", { name: /Sulfates/ })).toBeChecked();
    expect(screen.getByRole("button", { name: "Remove Linalool" })).toBeInTheDocument();
  });

  it("saves answers as they change", async () => {
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await u.click(screen.getByRole("radio", { name: /Combination/ }));
    const saved = JSON.parse(sessionStorage.getItem(ANSWERS_KEY) ?? "{}") as { skin_type?: string };
    expect(saved.skin_type).toBe("combination");
  });
});

async function toPhotoStep(u: ReturnType<typeof user>, concerns: string[] = []) {
  await screen.findByRole("heading", { name: "Your skin", hidden: true });
  await u.click(screen.getByRole("radio", { name: /^Oily/ }));
  await u.click(next());
  for (const c of concerns) await u.click(screen.getByRole("checkbox", { name: new RegExp(c) }));
  await continueTo(u, 3);
}
const upload = (u: ReturnType<typeof user>, name = "me.png") =>
  u.upload(document.getElementById("photo") as HTMLInputElement, file(name));

describe("photo step", () => {
  it("shows quality checks and the AI card, and applies acne only on confirm", async () => {
    const u = user();
    renderPage();
    await toPhotoStep(u);
    await upload(u);
    expect(await screen.findByText("Good resolution")).toBeInTheDocument();
    expect(screen.getByText("Your photo looks good")).toBeInTheDocument();
    expect(await screen.findByText("AI skin scan results")).toBeInTheDocument();
    expect(screen.getByText(/Moderate acne \(95% confidence\)/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Breakouts/, hidden: true })).not.toBeChecked();
    await u.click(screen.getByRole("button", { name: "Use these suggestions" }));
    expect(screen.getByRole("checkbox", { name: /Breakouts/, hidden: true })).toBeChecked();
    expect(JSON.parse(sessionStorage.getItem(AI_KEY) ?? "null")).toEqual({ acne: true });
  });

  it("does not claim an acne box the user already ticked", async () => {
    const u = user();
    renderPage();
    await toPhotoStep(u, ["Breakouts"]);
    await upload(u);
    await u.click(await screen.findByRole("button", { name: "Use these suggestions" }));
    expect(screen.getByRole("checkbox", { name: /Breakouts/, hidden: true })).toBeChecked();
    expect(JSON.parse(sessionStorage.getItem(AI_KEY) ?? "null")).toBeNull();
  });

  it("respects the four-concern cap when applying", async () => {
    const u = user();
    renderPage();
    await toPhotoStep(u, ["Oiliness", "Visible pores", "Dryness", "Redness"]);
    await upload(u);
    await u.click(await screen.findByRole("button", { name: "Use these suggestions" }));
    expect(screen.getByText("Breakouts was not added because four concerns are already ticked.")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Breakouts/, hidden: true })).not.toBeChecked();
    expect(JSON.parse(sessionStorage.getItem(AI_KEY) ?? "null")).toBeNull();
  });

  it("Remove photo clears the AI state and storage key", async () => {
    sessionStorage.setItem(AI_KEY, JSON.stringify({ acne: true }));
    const u = user();
    renderPage();
    await toPhotoStep(u);
    await upload(u);
    await screen.findByText("AI skin scan results");
    await u.click(screen.getByRole("button", { name: /Remove photo/ }));
    expect(sessionStorage.getItem(AI_KEY)).toBeNull();
    expect(screen.queryByText("AI skin scan results")).not.toBeInTheDocument();
    expect(screen.queryByText("Good resolution")).not.toBeInTheDocument();
  });

  it("ignores a slow AI result from a photo that was replaced", async () => {
    const u = user();
    renderPage();
    await toPhotoStep(u);
    let resolveFirst: (v: unknown) => void = () => undefined;
    mocks.analyseSkin
      .mockImplementationOnce(() => new Promise((r) => { resolveFirst = r; }))
      .mockResolvedValueOnce({ skinType: null, acne: { label: "Clear skin", level: -1, present: false, score: 0.97, all: [] } });
    await upload(u, "one.png");
    await screen.findByText("Scanning your skin…");
    await upload(u, "two.png");
    expect(await screen.findByText("No visible breakouts detected.")).toBeInTheDocument();
    resolveFirst(ACNE_HIGH);
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getByText("No visible breakouts detected.")).toBeInTheDocument();
    expect(screen.queryByText(/Moderate acne/)).not.toBeInTheDocument();
  });

  it("explains an unusable photo and skips the AI scan", async () => {
    mocks.checkPhoto.mockResolvedValue({
      ...fakePhoto({ usable: false }),
      checks: [{ id: "face", ok: false, label: "No face found. Face the camera in good light." }],
    });
    const u = user();
    renderPage();
    await toPhotoStep(u);
    await upload(u);
    expect(await screen.findByText("Try a different photo")).toBeInTheDocument();
    expect(screen.getByText("No face found. Face the camera in good light.")).toBeInTheDocument();
    expect(mocks.analyseSkin).not.toHaveBeenCalled();
  });

  it("shows a message when the file cannot be read", async () => {
    mocks.loadImage.mockRejectedValue(new Error("bad"));
    const u = user();
    renderPage();
    await toPhotoStep(u);
    await upload(u);
    expect(await screen.findByText("That file could not be read as an image.")).toBeInTheDocument();
  });

  it("falls back to a note when the models fail", async () => {
    mocks.preload.mockRejectedValue(new Error("offline"));
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const u = user();
    renderPage();
    await toPhotoStep(u);
    await upload(u);
    expect(await screen.findByText("AI skin scan isn't available right now. Your answers will be used.")).toBeInTheDocument();
  });
});

async function toResults(u: ReturnType<typeof user>) {
  await screen.findByRole("heading", { name: "Your skin", hidden: true });
  await u.click(screen.getByRole("radio", { name: /^Oily/ }));
  await u.click(screen.getByRole("radio", { name: /Highly sensitive/ }));
  await continueTo(u, 5);
}

describe("results", () => {
  it("renders the headline, tags, funnel, reasons, warnings and score bars", async () => {
    const u = user();
    renderPage();
    await toResults(u);
    expect(await screen.findByText("12 products fit your rules")).toBeInTheDocument();
    expect(mocks.recommend).toHaveBeenCalledWith(expect.objectContaining({
      skin_type: "oily", sensitivity: "high", limit: 5, category: "any", budget_min: 0, budget_max: 1000,
      avoid_families: ["fragrance", "essential_oils", "drying_alcohol"],
    }));
    const results = document.getElementById("results") as HTMLElement;
    const r = within(results);
    expect(r.getByText("Oily skin")).toBeInTheDocument();
    expect(r.getByText("Highly sensitive")).toBeInTheDocument();
    expect(r.getByText("No fragrance")).toBeInTheDocument();
    expect(r.getByText("From 500 products to your shortlist")).toBeInTheDocument();
    expect(r.getByText("488 removed by your rules")).toBeInTheDocument();
    expect(r.getByText(/eligible, ranked below/)).toBeInTheDocument();
    expect(r.getByText(/other categories/)).toBeInTheDocument();
    expect(r.getByText(/contain something you avoid/)).toBeInTheDocument();
    expect(r.getByText("Best match")).toBeInTheDocument();
    expect(r.getByRole("link", { name: "Niacinamide Serum" })).toHaveAttribute("href", "/products/p1");
    expect(r.getByText("Targets breakouts with niacinamide")).toBeInTheDocument();
    expect(r.getByText("Contains a strong active").closest("li")).toHaveClass("warn");
    expect(r.getByText("Concern match")).toBeInTheDocument();
    expect(r.getByText("81")).toBeInTheDocument();
    expect(r.getByText(/not a medical diagnosis/)).toBeInTheDocument();
    expect(document.getElementById("wizard")).toHaveClass("hidden");
  });

  it("shows 5 more with the same profile, then returns to the wizard on Edit answers", async () => {
    mocks.recommend.mockResolvedValue({ ...RESPONSE, eligible: 12 });
    const u = user();
    renderPage();
    await toResults(u);
    await u.click(await screen.findByRole("button", { name: "Show 5 more matches" }));
    await waitFor(() => expect(mocks.recommend).toHaveBeenCalledTimes(2));
    expect(mocks.recommend.mock.calls[1]?.[0]).toMatchObject({ limit: 10, skin_type: "oily" });
    await u.click(screen.getByRole("button", { name: /Edit answers/ }));
    expect(document.getElementById("wizard")).not.toHaveClass("hidden");
    expect(screen.getByRole("radio", { name: /^Oily/ })).toBeChecked();
  });

  it("disables 'Show 5 more' while the request is in flight and focuses the first new card", async () => {
    const two = { ...RESPONSE, eligible: 12, results: [
      ...RESPONSE.results,
      { ...RESPONSE.results[0]!, product: { ...PRODUCT, id: "p2", name: "Second Serum" } },
    ] };
    mocks.recommend.mockResolvedValueOnce({ ...RESPONSE, eligible: 12 });
    let release: (v: RecommendResponse) => void = () => undefined;
    mocks.recommend.mockImplementationOnce(() => new Promise<RecommendResponse>((r) => { release = r; }));
    const u = user();
    renderPage();
    await toResults(u);
    const more = await screen.findByRole("button", { name: "Show 5 more matches" });
    await u.click(more);
    await waitFor(() => expect(more).toBeDisabled());
    release(two);
    await waitFor(() => expect(screen.getByRole("link", { name: "Second Serum" })).toBeInTheDocument());
    await waitFor(() => expect(document.querySelector('#result-list [data-rank="1"]')).toHaveFocus());
    expect(screen.getByRole("button", { name: "Show 5 more matches" })).not.toBeDisabled();
  });

  it("shows the AI-confirmed line only while the answers still match", async () => {
    sessionStorage.setItem(AI_KEY, JSON.stringify({ skin: "oily", acne: true }));
    sessionStorage.setItem(ANSWERS_KEY, JSON.stringify({ skin_type: "oily", sensitivity: "low", concerns: ["acne"], category: "any", budget_min: 0, budget_max: 1000, avoid_families: [] }));
    const u = user();
    renderPage();
    await screen.findByRole("heading", { name: "Your skin", hidden: true });
    await continueTo(u, 5);
    expect(await screen.findByText("Skin type and breakouts were detected by AI skin scan and confirmed by you.")).toBeInTheDocument();
  });

  it("shows the empty state when nothing fits", async () => {
    mocks.recommend.mockResolvedValue({ ...RESPONSE, eligible: 0, results: [] });
    const u = user();
    renderPage();
    await toResults(u);
    expect(await screen.findByText("Nothing fits every rule yet")).toBeInTheDocument();
    expect(screen.getByText("Try loosening a rule")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show 5 more matches" })).not.toBeInTheDocument();
  });

  it("lists the 422 errors from the API in the wizard", async () => {
    mocks.recommend.mockRejectedValue(new ApiError(422, { errors: ["Budget is too high.", "Pick fewer concerns."] }));
    const u = user();
    renderPage();
    await toResults(u);
    await waitFor(() => expect(alertText()).toContain("Budget is too high."));
    expect(alertText()).toContain("Pick fewer concerns.");
    expect(document.getElementById("wizard")).not.toHaveClass("hidden");
    expect(next()).toBeEnabled();
  });
});
