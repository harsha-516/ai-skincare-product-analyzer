import { describe, expect, it } from "vitest";
import { measureConcerns, toLab, type FaceLandmarks } from "../src/ai/skinConcerns";

const W = 300;
const LM: FaceLandmarks = {
  rightEye: { x: 90, y: 110 }, leftEye: { x: 210, y: 110 }, nose: { x: 150, y: 180 }, mouth: { x: 150, y: 220 },
};
type RGB = [number, number, number];

/** A flat synthetic "face" with rectangles painted on it. */
function face(base: RGB, rects: [number, number, number, number, RGB][] = []) {
  const data = new Uint8ClampedArray(W * W * 4);
  for (let y = 0; y < W; y++) {
    for (let x = 0; x < W; x++) {
      const r = rects.find(([rx, ry, rw, rh]) => x >= rx && x < rx + rw && y >= ry && y < ry + rh);
      data.set([...(r ? r[4] : base), 255], (y * W + x) * 4);
    }
  }
  const out = measureConcerns(toLab(data, W, W), LM);
  return Object.fromEntries((out ?? []).map((f) => [f.concern, f.severity]));
}

const SKINS: RGB[] = [[224, 180, 155], [170, 120, 90], [100, 68, 52]];
const shade = ([r, g, b]: RGB, k: number): RGB => [r * k, g * k, b * k];

describe("photo concern measures", () => {
  it.each(SKINS.map((s) => [s]))("report nothing on even skin %j", (skin) => {
    expect(face(skin)).toEqual({ dark_circles: 0, dark_spots: 0, redness: 0, oiliness: 0 });
  });

  it("finds darkening under both eyes", () => {
    const dark = shade(SKINS[1]!, 0.7);
    const r = face(SKINS[1]!, [[60, 130, 60, 28, dark], [180, 130, 60, 28, dark]]);
    expect(r.dark_circles).toBeGreaterThan(0.5);
    expect(r.redness).toBe(0);
  });

  it("ignores a shadow under one eye only", () => {
    expect(face(SKINS[1]!, [[60, 130, 60, 28, shade(SKINS[1]!, 0.7)]]).dark_circles).toBe(0);
  });

  it("finds small dark patches on the cheeks", () => {
    const dots: [number, number, number, number, RGB][] = [];
    for (let x = 60; x < 108; x += 12) {
      for (let y = 165; y < 210; y += 12) dots.push([x, y, 5, 5, shade(SKINS[1]!, 0.75)], [x + 130, y, 5, 5, shade(SKINS[1]!, 0.75)]);
    }
    expect(face(SKINS[1]!, dots).dark_spots).toBeGreaterThan(0.25);
  });

  it("finds red cheeks", () => {
    const red: RGB = [200, 105, 95];
    expect(face(SKINS[1]!, [[58, 165, 52, 48, red], [190, 165, 52, 48, red]]).redness).toBeGreaterThan(0.5);
  });

  it("finds highlights on the forehead", () => {
    expect(face(SKINS[1]!, [[120, 45, 30, 20, [235, 228, 222]]]).oiliness).toBeGreaterThan(0.5);
  });

  it("does not measure a tiny face", () => {
    const lm = { ...LM, leftEye: { x: 120, y: 110 } };
    expect(measureConcerns(toLab(new Uint8ClampedArray(W * W * 4), W, W), lm)).toBeNull();
  });
});
