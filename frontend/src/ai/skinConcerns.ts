// Visible skin concerns measured from the face crop with plain image processing (no trained model).
// Every measure compares one part of the same face with another, in CIELAB colour, so it depends
// less on skin tone and exposure than a fixed colour threshold would. The cut-offs below are
// hand-set and have NOT been evaluated on labelled photos: results are "possible signs" that the
// user confirms, never a diagnosis. Runs in the browser; the photo is never uploaded.

export interface Point { x: number; y: number }
/** Face detector keypoints, in pixels of the face crop. */
export interface FaceLandmarks { rightEye: Point; leftEye: Point; nose: Point; mouth: Point }

export type ScanConcern = "dark_circles" | "dark_spots" | "redness" | "oiliness";
export interface ConcernFinding { concern: ScanConcern; severity: number; level: "none" | "mild" | "moderate" | "strong" }

/** [measure at which severity is 0, measure at which it is 1] */
export const RANGES: Record<ScanConcern, readonly [number, number]> = {
  dark_circles: [4, 16], // L* points the under-eye is darker than the cheek below it
  dark_spots: [0.03, 0.18], // share of upper-cheek pixels clearly darker than their surroundings
  redness: [0.04, 0.35], // share of cheek and nose pixels clearly redder than the forehead and chin
  oiliness: [0.02, 0.18], // share of forehead and nose pixels that are bright, washed-out highlights
};
/** Severity from which a finding is offered to the user. */
export const FLAG_AT = 0.25;

const EYE_GAP = 120; // the face is resampled so the eyes are this far apart, in pixels
export const MIN_EYE_GAP = 50; // smaller faces carry too little detail to measure

export interface Lab { L: Float32Array; a: Float32Array; b: Float32Array; w: number; h: number }

const linear = (v: number): number => {
  const c = v / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
};
const f = (t: number): number => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);

export function toLab(rgba: Uint8ClampedArray, w: number, h: number): Lab {
  const L = new Float32Array(w * h);
  const a = new Float32Array(w * h);
  const b = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) {
    const r = linear(rgba[i * 4] ?? 0);
    const g = linear(rgba[i * 4 + 1] ?? 0);
    const bl = linear(rgba[i * 4 + 2] ?? 0);
    const x = f((0.4124 * r + 0.3576 * g + 0.1805 * bl) / 0.95047);
    const y = f(0.2126 * r + 0.7152 * g + 0.0722 * bl);
    const z = f((0.0193 * r + 0.1192 * g + 0.9505 * bl) / 1.08883);
    L[i] = 116 * y - 16;
    a[i] = 500 * (x - y);
    b[i] = 200 * (y - z);
  }
  return { L, a, b, w, h };
}

/** A box centred on (cx, cy), all in units of the eye gap, in face coordinates (u across, v down). */
type Patch = readonly [cx: number, cy: number, width: number, height: number];

// Just below the lower lid, where circles sit. Any lower and the patch is mostly plain cheek.
const UNDER_EYES: readonly Patch[] = [[-0.48, 0.21, 0.36, 0.11], [0.48, 0.21, 0.36, 0.11]];
const CHEEKS_HIGH: readonly Patch[] = [[-0.55, 0.62, 0.36, 0.2], [0.55, 0.62, 0.36, 0.2]];
const CHEEKS: readonly Patch[] = [[-0.55, 0.65, 0.42, 0.38], [0.55, 0.65, 0.42, 0.38]];
const CHEEKS_HIGH_OUTER: readonly Patch[] = [[-0.6, 0.54, 0.34, 0.28], [0.6, 0.54, 0.34, 0.28]];
const FOREHEAD: readonly Patch[] = [[0, -0.48, 0.8, 0.24]];

/** Pixel indices inside the patches, following the tilt of the eye line. */
function pixels(lab: Lab, lm: FaceLandmarks, patches: readonly Patch[]): number[] {
  const mid = { x: (lm.leftEye.x + lm.rightEye.x) / 2, y: (lm.leftEye.y + lm.rightEye.y) / 2 };
  let dx = lm.leftEye.x - lm.rightEye.x;
  let dy = lm.leftEye.y - lm.rightEye.y;
  if (dx < 0) { dx = -dx; dy = -dy; }
  const gap = Math.hypot(dx, dy);
  const cos = dx / gap;
  const sin = dy / gap;
  const out: number[] = [];
  for (const [cx, cy, pw, ph] of patches) {
    const nu = Math.ceil(pw * gap);
    const nv = Math.ceil(ph * gap);
    for (let j = 0; j < nv; j++) {
      for (let i = 0; i < nu; i++) {
        const u = (cx - pw / 2) * gap + i;
        const v = (cy - ph / 2) * gap + j;
        const x = Math.round(mid.x + u * cos - v * sin);
        const y = Math.round(mid.y + u * sin + v * cos);
        if (x >= 0 && y >= 0 && x < lab.w && y < lab.h) out.push(y * lab.w + x);
      }
    }
  }
  return out;
}

function median(values: Float32Array, idx: readonly number[]): number {
  const s = idx.map((i) => values[i] ?? 0).sort((p, q) => p - q);
  return s[Math.floor(s.length / 2)] ?? 0;
}

/** Mean of L in a square around each pixel, from a summed-area table. */
function localMean(lab: Lab, radius: number): (i: number) => number {
  const { L, w, h } = lab;
  const W = w + 1;
  const sum = new Float64Array(W * (h + 1));
  for (let y = 0; y < h; y++) {
    let row = 0;
    for (let x = 0; x < w; x++) {
      row += L[y * w + x] ?? 0;
      sum[(y + 1) * W + x + 1] = (sum[y * W + x + 1] ?? 0) + row;
    }
  }
  return (i) => {
    const x = i % w;
    const y = Math.floor(i / w);
    const x0 = Math.max(0, x - radius);
    const y0 = Math.max(0, y - radius);
    const x1 = Math.min(w, x + radius + 1);
    const y1 = Math.min(h, y + radius + 1);
    const s = (sum[y1 * W + x1] ?? 0) - (sum[y0 * W + x1] ?? 0) - (sum[y1 * W + x0] ?? 0) + (sum[y0 * W + x0] ?? 0);
    return s / ((x1 - x0) * (y1 - y0));
  };
}

const share = (idx: readonly number[], hit: (i: number) => boolean): number =>
  idx.length ? idx.filter(hit).length / idx.length : 0;

export function finding(concern: ScanConcern, measure: number): ConcernFinding {
  const [lo, hi] = RANGES[concern];
  const severity = Math.round(Math.min(1, Math.max(0, (measure - lo) / (hi - lo))) * 100) / 100;
  const level = severity < FLAG_AT ? "none" : severity < 0.5 ? "mild" : severity < 0.75 ? "moderate" : "strong";
  return { concern, severity, level };
}

/** Measure each concern. Returns null when the face regions fall mostly outside the picture. */
export function measureConcerns(lab: Lab, lm: FaceLandmarks): ConcernFinding[] | null {
  const gap = Math.hypot(lm.leftEye.x - lm.rightEye.x, lm.leftEye.y - lm.rightEye.y);
  if (gap < MIN_EYE_GAP) return null;
  const nose: Patch = [0, (lm.nose.y - (lm.leftEye.y + lm.rightEye.y) / 2) / gap - 0.12, 0.28, 0.34];
  const chin: Patch = [0, (lm.mouth.y - (lm.leftEye.y + lm.rightEye.y) / 2) / gap + 0.38, 0.42, 0.18];
  const regions = [UNDER_EYES, CHEEKS, FOREHEAD].map((p) => pixels(lab, lm, p));
  if (regions.some((r) => r.length < 100)) return null;

  const under = [0, 1].map((side) => {
    const eye = pixels(lab, lm, [UNDER_EYES[side] as Patch]);
    const cheek = pixels(lab, lm, [CHEEKS_HIGH[side] as Patch]);
    return median(lab.L, cheek) - median(lab.L, eye);
  });
  // The smaller of the two sides: a shadow from side lighting darkens one eye far more than the other.
  const circles = Math.min(...under);

  // Upper cheeks only: a fringe over the forehead and smile lines both read as dark spots.
  const spotArea = pixels(lab, lm, CHEEKS_HIGH_OUTER);
  const around = localMean(lab, Math.round(gap * 0.12));
  const typical = median(lab.L, spotArea);
  // Very dark pixels are hair, brows or nostrils rather than pigmentation.
  const spots = share(spotArea, (i) => {
    const l = lab.L[i] ?? 0;
    return l > typical - 30 && around(i) - l > 5;
  });

  const baseA = median(lab.a, pixels(lab, lm, [...FOREHEAD, chin]));
  const red = share(pixels(lab, lm, [...CHEEKS, nose]), (i) => (lab.a[i] ?? 0) - baseA > 5);

  const tZone = pixels(lab, lm, [...FOREHEAD, nose]);
  const baseL = median(lab.L, tZone);
  const baseC = Math.hypot(median(lab.a, tZone), median(lab.b, tZone));
  const shine = share(tZone, (i) => (lab.L[i] ?? 0) - baseL > 12 && Math.hypot(lab.a[i] ?? 0, lab.b[i] ?? 0) < baseC);

  return [
    finding("dark_circles", circles), finding("dark_spots", spots),
    finding("redness", red), finding("oiliness", shine),
  ];
}

/** Resample the face crop to a standard size and measure it. */
export function analyseConcerns(faceCanvas: HTMLCanvasElement, lm: FaceLandmarks): ConcernFinding[] | null {
  const gap = Math.hypot(lm.leftEye.x - lm.rightEye.x, lm.leftEye.y - lm.rightEye.y);
  if (gap < MIN_EYE_GAP) return null;
  const scale = Math.min(1, EYE_GAP / gap);
  const w = Math.max(1, Math.round(faceCanvas.width * scale));
  const h = Math.max(1, Math.round(faceCanvas.height * scale));
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) return null;
  ctx.drawImage(faceCanvas, 0, 0, w, h);
  const at = (p: Point): Point => ({ x: p.x * scale, y: p.y * scale });
  return measureConcerns(toLab(ctx.getImageData(0, 0, w, h).data, w, h), {
    rightEye: at(lm.rightEye), leftEye: at(lm.leftEye), nose: at(lm.nose), mouth: at(lm.mouth),
  });
}
