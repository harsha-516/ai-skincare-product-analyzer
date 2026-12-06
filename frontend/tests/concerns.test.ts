import { describe, expect, it } from "vitest";
import {
  DETECT_MIN, DETECTOR_LABELS, SCAN_CONCERNS, WRINKLE_MIN, detectionsFrom, findingsFrom,
} from "../src/ai/skinConcerns";

const box = { xmin: 10, ymin: 10, xmax: 40, ymax: 30 };
const raw = (label: string, score: number) => ({ label, score, box });
const byConcern = (f: ReturnType<typeof findingsFrom>) => Object.fromEntries(f.map((x) => [x.concern, x]));

describe("skin-sign detections", () => {
  it("maps every detector class to a photo concern", () => {
    for (const c of Object.values(DETECTOR_LABELS)) expect(SCAN_CONCERNS).toContain(c);
    expect(DETECTOR_LABELS["Dark-Spots"]).toBe("dark_spots");
    expect(DETECTOR_LABELS.Eyebags).toBe("dark_circles");
  });

  it("drops low-confidence boxes and unknown classes", () => {
    const out = detectionsFrom([raw("Dark-Spots", 0.9), raw("Dark-Spots", DETECT_MIN - 0.01), raw("Freckle", 0.99)]);
    expect(out).toEqual([{ label: "Dark-Spots", concern: "dark_spots", score: 0.9, box }]);
  });

  it("reports one finding per concern with the best score and the box count", () => {
    const f = byConcern(findingsFrom(detectionsFrom([
      raw("Dark-Spots", 0.62), raw("Dark-Spots", 0.81), raw("Eyebags", 0.7), raw("Blackheads", 0.66),
    ]), null));
    expect(Object.keys(f).sort()).toEqual([...SCAN_CONCERNS].sort());
    expect(f.dark_spots).toEqual({ concern: "dark_spots", score: 0.81, count: 2, found: true });
    expect(f.dark_circles?.found).toBe(true);
    expect(f.pores?.count).toBe(1);
    expect(f.redness).toEqual({ concern: "redness", score: 0, count: 0, found: false });
  });

  it("uses the wrinkle model only at or above its cut-off", () => {
    expect(byConcern(findingsFrom([], WRINKLE_MIN - 0.01)).ageing?.found).toBe(false);
    const f = byConcern(findingsFrom([], 0.77)).ageing;
    expect(f).toEqual({ concern: "ageing", score: 0.77, count: 0, found: true });
  });

  it("finds nothing on an empty result", () => {
    expect(findingsFrom([], null).every((x) => !x.found && x.score === 0)).toBe(true);
  });
});
