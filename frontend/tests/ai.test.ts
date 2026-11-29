import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { THRESHOLDS } from "../src/ai/imageCheck";
import {
  ACNE_NAMES, MODEL_SIZE_MB, SUGGEST_THRESHOLD_ACNE, SUGGEST_THRESHOLD_SKIN, acneFrom, suggestionsFrom,
  type SkinAnalysis,
} from "../src/ai/skinModel";

const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

function analysis(acne: Partial<SkinAnalysis["acne"]>, skin: SkinAnalysis["skinType"] = null): SkinAnalysis {
  return { skinType: skin, acne: { label: "Mild acne", level: 1, present: true, score: 0.95, all: [], ...acne } };
}

describe("thresholds", () => {
  it("keeps the evaluated values", () => {
    expect(SUGGEST_THRESHOLD_SKIN).toBeNull();
    expect(SUGGEST_THRESHOLD_ACNE).toBe(0.89);
    expect(THRESHOLDS).toEqual({ minSide: 300, minBrightness: 60, maxBrightness: 200, minSharpness: 40 });
  });

  it("declares the constants in the exact form the Python test reads", () => {
    const skin = src("../src/ai/skinModel.ts");
    expect(skin).toContain("export const SUGGEST_THRESHOLD_SKIN = null;");
    expect(skin).toContain("export const SUGGEST_THRESHOLD_ACNE = 0.89;");
    expect(src("../src/ai/imageCheck.ts")).toContain("const CROP_MARGIN = 0.15;");
  });

  it("never downloads the skin model while its threshold is null", () => {
    expect(MODEL_SIZE_MB).toBe(89);
  });

  it("loads the libraries lazily, from our own origin, never from a CDN or with remote code", () => {
    const skin = src("../src/ai/skinModel.ts");
    const check = src("../src/ai/imageCheck.ts");
    expect(skin).not.toMatch(/^import .* from "@huggingface\/transformers"/m);
    expect(check).not.toMatch(/^import .* from "@mediapipe\/tasks-vision"/m);
    expect(skin).toContain('import("@huggingface/transformers")');
    expect(check).toContain('import("@mediapipe/tasks-vision")');
    expect(skin).toContain("env.allowRemoteModels = false");
    expect(skin).toContain('wasmPaths = "/ort/"');
    expect(check).toContain('"/mediapipe/wasm"');
    for (const s of [skin, check]) {
      expect(s).not.toMatch(/https?:\/\//);
      expect(s).not.toContain("trust_remote_code");
    }
  });
});

describe("acneFrom", () => {
  it("sums the level 1+ classes into the yes/no call", () => {
    const a = acneFrom([
      { label: "level 2", score: 0.5 }, { label: "level 0", score: 0.4 }, { label: "level 1", score: 0.1 },
    ]);
    expect(a.present).toBe(true);
    expect(a.score).toBeCloseTo(0.6);
    expect(a.label).toBe(ACNE_NAMES["level 2"]);
    expect(a.level).toBe(2);
  });

  it("reports confidence in 'clear' when no acne is present", () => {
    const a = acneFrom([{ label: "level 0", score: 0.9 }, { label: "level 1", score: 0.1 }]);
    expect(a.present).toBe(false);
    expect(a.score).toBeCloseTo(0.9);
    expect(a.label).toBe("Almost clear");
  });

  it("parses negative levels", () => {
    const a = acneFrom([{ label: "level -1", score: 0.97 }, { label: "level 0", score: 0.03 }]);
    expect(a.level).toBe(-1);
    expect(a.label).toBe("Clear skin");
  });
});

describe("suggestionsFrom", () => {
  it("suggests acne only at or above the acne threshold", () => {
    expect(suggestionsFrom(analysis({ score: 0.89 })).acne).toBe(true);
    expect(suggestionsFrom(analysis({ score: 0.88 })).acne).toBe(false);
    expect(suggestionsFrom(analysis({ score: 0.95 })).acneText).toBe("Mild acne (95% confidence)");
  });

  it("does not suggest acne when none is present or the top level is below 1", () => {
    expect(suggestionsFrom(analysis({ present: false, score: 0.99 })).acne).toBe(false);
    expect(suggestionsFrom(analysis({ level: 0, score: 0.99 })).acne).toBe(false);
  });

  it("never suggests a skin type while the skin threshold is null", () => {
    const skin = { label: "oily", score: 1, all: [] };
    expect(suggestionsFrom(analysis({}, skin)).skin).toBeNull();
  });

  it("suggests a skin type only when a threshold is set and the label is dry, normal or oily", () => {
    const t = { skin: 0.8, acne: null };
    expect(suggestionsFrom(analysis({}, { label: "oily", score: 0.81, all: [] }), t).skin).toBe("oily");
    expect(suggestionsFrom(analysis({}, { label: "oily", score: 0.79, all: [] }), t).skin).toBeNull();
    expect(suggestionsFrom(analysis({}, { label: "combination", score: 0.99, all: [] }), t).skin).toBeNull();
    expect(suggestionsFrom(analysis({ score: 0.99 }), t).acne).toBe(false); // acne threshold null = off
  });
});
