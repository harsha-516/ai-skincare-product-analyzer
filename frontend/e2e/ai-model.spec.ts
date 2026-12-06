import { readdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "./fixtures";

// @slow: downloads the 89 MB int8 acne model from our own server and runs it in a real browser.
// It loads the same lazy transformers.js chunk the app uses (hashed file name read from dist/) and the
// same settings as src/ai/skinModel.ts, then classifies a small canvas.
test.describe("@slow AI model", () => {
  test.setTimeout(180_000);

  test("AI model loads from /ort/ and /models/ and classifies a canvas", async ({ page, problems }) => {
    const chunk = readdirSync(join(process.cwd(), "dist", "assets")).find((f) => /^transformers\.web-.*\.js$/.test(f));
    expect(chunk, "transformers chunk in dist/assets").toBeTruthy();

    const requested: string[] = [];
    page.on("request", (r) => requested.push(new URL(r.url()).pathname));

    await page.goto("/analyze");
    const result = await page.evaluate(async (url) => {
      const m = await import(/* @vite-ignore */ url);
      m.env.allowRemoteModels = false;
      m.env.allowLocalModels = true;
      m.env.localModelPath = "/models/";
      m.env.backends.onnx.wasm.wasmPaths = "/ort/";
      const pipe = await m.pipeline("image-classification", "acne", { dtype: "q8" });
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 64;
      const ctx = canvas.getContext("2d") as CanvasRenderingContext2D;
      ctx.fillStyle = "#c8957a";
      ctx.fillRect(0, 0, 64, 64);
      const out = await pipe(m.RawImage.fromCanvas(canvas), { top_k: 3 });
      return out as { label: string; score: number }[];
    }, `/assets/${chunk}`);

    expect(result.length).toBe(3);
    expect(result[0]?.label).toMatch(/level/i);
    expect(result.reduce((s, r) => s + r.score, 0)).toBeGreaterThan(0.5);

    expect(requested.some((p) => p.startsWith("/models/acne/onnx/model_quantized.onnx"))).toBe(true);
    expect(requested.some((p) => /^\/ort\/ort-wasm-simd-threaded.*\.wasm$/.test(p))).toBe(true);
    expect(requested.filter((p) => p.startsWith("/assets/") && p.endsWith(".wasm"))).toEqual([]);
    console.log("ort files requested:", requested.filter((p) => p.startsWith("/ort/")).join(", "));
    expect(problems.csp).toEqual([]);
  });

  test("wrinkle model loads from /models/ and classifies a canvas", async ({ page, problems }) => {
    const chunk = readdirSync(join(process.cwd(), "dist", "assets")).find((f) => /^transformers\.web-.*\.js$/.test(f));
    expect(chunk, "transformers chunk in dist/assets").toBeTruthy();
    const requested: string[] = [];
    page.on("request", (r) => requested.push(new URL(r.url()).pathname));

    await page.goto("/analyze");
    const result = await page.evaluate(async (url) => {
      const m = await import(/* @vite-ignore */ url);
      m.env.allowRemoteModels = false;
      m.env.allowLocalModels = true;
      m.env.localModelPath = "/models/";
      m.env.backends.onnx.wasm.wasmPaths = "/ort/";
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 256;
      const ctx = canvas.getContext("2d") as CanvasRenderingContext2D;
      ctx.fillStyle = "#c8957a";
      ctx.fillRect(0, 0, 256, 256);
      const wrinkles = await m.pipeline("image-classification", "wrinkles", { dtype: "q8" });
      const w = await wrinkles(m.RawImage.fromCanvas(canvas), { top_k: 2 });
      return { wrinkle: w as { label: string; score: number }[] };
    }, `/assets/${chunk}`);

    expect(result.wrinkle.map((r) => r.label).sort()).toEqual(["non-wrinkle", "wrinkle"]);
    expect(requested.some((p) => p.startsWith("/models/wrinkles/onnx/model_quantized.onnx"))).toBe(true);
    expect(problems.csp).toEqual([]);
  });
});
