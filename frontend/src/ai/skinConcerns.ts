// Visible skin concerns from two open-source pretrained models, run in the browser on the whole
// face crop (no hand-placed regions, no colour rules):
//  - "skin-problems": a DETR object detector (Doha000/detr-skin-problems) that boxes acne,
//    blackheads, dark spots, enlarged pores, eye bags, redness, whiteheads and wrinkles;
//  - "wrinkles": a ViT classifier (imfarzanansari/skintelligent-wrinkles, MIT), wrinkle / none.
// Both are int8 ONNX files served from our own origin (public/models/); the photo is never uploaded.
// Neither model has been evaluated on labelled photos by us (no openly licensed labelled set
// exists for these signs), so the cut-offs below are hand-set and results are "possible signs"
// the user confirms, never a diagnosis. Models and licences: models/SOURCES.md.

import { lib, loadPipeline, type Classifier } from "./skinModel";

/** Concerns the photo step can report; ids match the catalogue's concerns. */
export type ScanConcern = "acne" | "pores" | "dark_spots" | "dark_circles" | "redness" | "ageing";
export const SCAN_CONCERNS: readonly ScanConcern[] = [
  "dark_spots", "dark_circles", "redness", "pores", "ageing", "acne",
];

/** Detector class (its config.json id2label) -> catalogue concern. */
export const DETECTOR_LABELS: Record<string, ScanConcern> = {
  "Dark-Spots": "dark_spots",
  Eyebags: "dark_circles", // the catalogue concern is "dark circles and puffiness"
  "Skin-Redness": "redness",
  "Englarged-Pores": "pores", // spelling as in the model's config
  Blackheads: "pores",
  Wrinkles: "ageing",
  Acne: "acne",
  Whiteheads: "acne",
};

/** Hand-set, not evaluated: lowest detector confidence for a box to count. */
export const DETECT_MIN = 0.5;
/** Hand-set, not evaluated: lowest wrinkle-classifier probability to count. */
export const WRINKLE_MIN = 0.5;

/** Approximate int8 download sizes in MB, cached by the browser after the first scan. */
export const CONCERN_MODELS_MB = { detector: 43, wrinkles: 89 };

export interface Box { xmin: number; ymin: number; xmax: number; ymax: number }
export interface Detection { label: string; concern: ScanConcern; score: number; box: Box }
export interface ConcernFinding {
  concern: ScanConcern;
  /** Highest model confidence for this concern, 0-1 (0 when nothing was found). */
  score: number;
  /** Boxes the detector drew for it. */
  count: number;
  /** True when a model found it at or above its cut-off. */
  found: boolean;
}
export interface ConcernScan { detections: Detection[]; wrinkleScore: number | null; findings: ConcernFinding[] }

interface RawDetection { label: string; score: number; box: Box }
type Detector = (image: unknown, opts: { threshold: number; percentage: boolean }) => Promise<RawDetection[]>;

/** Keep boxes of known classes at or above the cut-off, tagged with their concern. */
export function detectionsFrom(raw: readonly RawDetection[], min = DETECT_MIN): Detection[] {
  return raw.flatMap((d) => {
    const concern = DETECTOR_LABELS[d.label];
    return concern && d.score >= min ? [{ label: d.label, concern, score: d.score, box: d.box }] : [];
  });
}

/** One finding per concern, from the detector boxes and the wrinkle classifier. */
export function findingsFrom(dets: readonly Detection[], wrinkleScore: number | null): ConcernFinding[] {
  return SCAN_CONCERNS.map((concern) => {
    const mine = dets.filter((d) => d.concern === concern);
    let score = mine.reduce((m, d) => Math.max(m, d.score), 0);
    if (concern === "ageing" && wrinkleScore !== null && wrinkleScore >= WRINKLE_MIN) {
      score = Math.max(score, wrinkleScore);
    }
    return { concern, score: Math.round(score * 100) / 100, count: mine.length, found: score > 0 };
  });
}

/** Start downloading both models (call when the user picks a photo). */
export function preloadConcernModels(): Promise<[Detector, Classifier]> {
  return Promise.all([
    loadPipeline<Detector>("skin-problems", "object-detection"),
    loadPipeline<Classifier>("wrinkles"),
  ]);
}

const wrinkleOf = (all: readonly { label: string; score: number }[]): number =>
  all.find((r) => String(r.label).toLowerCase() === "wrinkle")?.score ?? 0;

/** Run both models on the face crop. */
export async function analyseConcerns(faceCanvas: HTMLCanvasElement): Promise<ConcernScan> {
  const { RawImage } = await lib();
  const image = RawImage.fromCanvas(faceCanvas);
  const [detector, wrinkles] = await preloadConcernModels();
  const raw = await detector(image, { threshold: DETECT_MIN, percentage: false });
  const wrinkleScore = wrinkleOf(await wrinkles(image, { top_k: 2 }));
  const detections = detectionsFrom(raw);
  return { detections, wrinkleScore, findings: findingsFrom(detections, wrinkleScore) };
}

/** Outline colours for the preview, one per concern. */
export const CONCERN_COLOURS: Record<ScanConcern, string> = {
  dark_spots: "#8a4b2a", dark_circles: "#5b4fa8", redness: "#d03b3b",
  pores: "#2f7d6d", ageing: "#c98a12", acne: "#c2407a",
};

/** A copy of the face crop with each detection outlined, scaled to at most `maxSide` pixels. */
export function drawDetections(faceCanvas: HTMLCanvasElement, dets: readonly Detection[], maxSide = 360): HTMLCanvasElement {
  const scale = Math.min(1, maxSide / Math.max(faceCanvas.width, faceCanvas.height));
  const out = document.createElement("canvas");
  out.width = Math.max(1, Math.round(faceCanvas.width * scale));
  out.height = Math.max(1, Math.round(faceCanvas.height * scale));
  out.setAttribute("role", "img");
  out.setAttribute("aria-label", `Your face with ${dets.length} marked area${dets.length === 1 ? "" : "s"}`);
  const ctx = out.getContext("2d");
  if (!ctx) return out;
  ctx.drawImage(faceCanvas, 0, 0, out.width, out.height);
  ctx.lineWidth = 2;
  for (const d of dets) {
    ctx.strokeStyle = CONCERN_COLOURS[d.concern];
    ctx.strokeRect(d.box.xmin * scale, d.box.ymin * scale, (d.box.xmax - d.box.xmin) * scale, (d.box.ymax - d.box.ymin) * scale);
  }
  return out;
}
