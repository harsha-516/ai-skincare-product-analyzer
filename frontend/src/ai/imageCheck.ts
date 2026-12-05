// Face detection and photo quality checks. Runs entirely in the browser; the photo is never
// uploaded or stored. For one usable face it also returns `faceCanvas`, an unmarked crop of the
// face (box enlarged by about 15%) that skinModel.ts feeds to the open-source models, also in
// the browser. The questionnaire answers always stay in charge.
//
// MediaPipe is loaded lazily, with its wasm and the BlazeFace model served from our own origin.

export const THRESHOLDS = {
  minSide: 300, // pixels on the shorter side of the original image
  minBrightness: 60, // mean luma, 0-255
  maxBrightness: 200,
  minSharpness: 40, // variance of the Laplacian on the 512-px working copy
};

import type { FaceLandmarks } from "./skinConcerns";

const MP_WASM = "/mediapipe/wasm";
const MODEL_URL = "/mediapipe/blaze_face_short_range.tflite";

interface Box { originX: number; originY: number; width: number; height: number }
interface Face { boundingBox?: Box; keypoints?: { x: number; y: number }[] } // keypoints are 0-1
interface Detector { detect(image: HTMLCanvasElement): { detections: Face[] } }

export interface PhotoCheck { id: string; ok: boolean | null; label: string }
export interface PhotoResult {
  canvas: HTMLCanvasElement;
  checks: PhotoCheck[];
  usable: boolean;
  faceError: unknown;
  faceBox: Box | null;
  faceCanvas: HTMLCanvasElement | null;
  /** Eyes, nose and mouth in faceCanvas pixels. */
  landmarks?: FaceLandmarks | null;
}

interface Region { x0: number; y0: number; x1: number; y1: number }

let detectorPromise: Promise<Detector> | undefined;
function getDetector(): Promise<Detector> {
  if (!detectorPromise) {
    detectorPromise = (async () => {
      const vision = await import("@mediapipe/tasks-vision");
      const fileset = await vision.FilesetResolver.forVisionTasks(MP_WASM);
      return (await vision.FaceDetector.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: MODEL_URL },
        runningMode: "IMAGE",
        minDetectionConfidence: 0.5,
      })) as unknown as Detector;
    })().catch((err: unknown) => {
      detectorPromise = undefined;
      throw err;
    });
  }
  return detectorPromise;
}

export async function loadImage(file: Blob): Promise<HTMLImageElement> {
  const url = URL.createObjectURL(file);
  try {
    return await new Promise<HTMLImageElement>((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error("Not a readable image"));
      img.src = url;
    });
  } finally {
    // The pixels stay in the Image element in memory only.
    URL.revokeObjectURL(url);
  }
}

function toWorkingCanvas(img: HTMLImageElement, maxSide = 512) {
  const scale = Math.min(1, maxSide / Math.max(img.naturalWidth, img.naturalHeight));
  const w = Math.round(img.naturalWidth * scale);
  const h = Math.round(img.naturalHeight * scale);
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("Canvas is not available");
  ctx.drawImage(img, 0, 0, w, h);
  return { canvas, ctx, w, h };
}

function grayscale(data: Uint8ClampedArray, w: number, h: number): Float32Array {
  const g = new Float32Array(w * h);
  for (let i = 0, j = 0; j < g.length; i += 4, j++) {
    g[j] = 0.299 * (data[i] ?? 0) + 0.587 * (data[i + 1] ?? 0) + 0.114 * (data[i + 2] ?? 0);
  }
  return g;
}

// Variance of the 4-neighbour Laplacian over a region (same measure as OpenCV's
// cv2.Laplacian(gray, CV_64F).var() with the default 3x3 kernel).
function laplacianVariance(g: Float32Array, w: number, region: Region): number {
  const { x0, y0, x1, y1 } = region;
  let sum = 0;
  let sumSq = 0;
  let n = 0;
  for (let y = Math.max(1, y0); y < Math.min(y1, g.length / w - 1); y++) {
    for (let x = Math.max(1, x0); x < Math.min(x1, w - 1); x++) {
      const i = y * w + x;
      const v = (g[i - w] ?? 0) + (g[i + w] ?? 0) + (g[i - 1] ?? 0) + (g[i + 1] ?? 0) - 4 * (g[i] ?? 0);
      sum += v;
      sumSq += v * v;
      n++;
    }
  }
  if (!n) return 0;
  const mean = sum / n;
  return sumSq / n - mean * mean;
}

function meanOver(g: Float32Array, w: number, region: Region): number {
  let s = 0;
  let n = 0;
  for (let y = region.y0; y < region.y1; y++) {
    for (let x = region.x0; x < region.x1; x++) {
      s += g[y * w + x] ?? 0;
      n++;
    }
  }
  return n ? s / n : 0;
}

const CROP_MARGIN = 0.15;

// Unmarked crop of the face box from the original image (not the downscaled working copy).
function cropFace(img: HTMLImageElement, box: Box, scale: number): HTMLCanvasElement {
  const bw = box.width / scale;
  const bh = box.height / scale;
  const x0 = Math.max(0, Math.floor(box.originX / scale - bw * CROP_MARGIN));
  const y0 = Math.max(0, Math.floor(box.originY / scale - bh * CROP_MARGIN));
  const x1 = Math.min(img.naturalWidth, Math.ceil(box.originX / scale + bw * (1 + CROP_MARGIN)));
  const y1 = Math.min(img.naturalHeight, Math.ceil(box.originY / scale + bh * (1 + CROP_MARGIN)));
  const out = document.createElement("canvas");
  out.width = Math.max(1, x1 - x0);
  out.height = Math.max(1, y1 - y0);
  out.getContext("2d")?.drawImage(img, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
  return out;
}

// BlazeFace keypoint order: right eye, left eye, nose tip, mouth, then the two ears.
export function cropLandmarks(face: Face, box: Box, w: number, h: number, scale: number): FaceLandmarks | null {
  const k = face.keypoints;
  if (!k || k.length < 4) return null;
  // Same origin as cropFace, in original-image pixels.
  const x0 = Math.max(0, Math.floor(box.originX / scale - (box.width / scale) * CROP_MARGIN));
  const y0 = Math.max(0, Math.floor(box.originY / scale - (box.height / scale) * CROP_MARGIN));
  const at = (i: number) => ({ x: ((k[i]?.x ?? 0) * w) / scale - x0, y: ((k[i]?.y ?? 0) * h) / scale - y0 });
  return { rightEye: at(0), leftEye: at(1), nose: at(2), mouth: at(3) };
}

export async function checkPhoto(img: HTMLImageElement): Promise<PhotoResult> {
  const { canvas, ctx, w, h } = toWorkingCanvas(img);
  const g = grayscale(ctx.getImageData(0, 0, w, h).data, w, h);
  const checks: PhotoCheck[] = [];

  const shortSide = Math.min(img.naturalWidth, img.naturalHeight);
  checks.push({
    id: "size", ok: shortSide >= THRESHOLDS.minSide,
    label: shortSide >= THRESHOLDS.minSide ? "Good resolution" : "Photo is too small. Try a higher-quality photo.",
  });

  let faces: Face[] | null = null;
  let faceError: unknown = null;
  try {
    const detector = await getDetector();
    faces = detector.detect(canvas).detections;
  } catch (err) {
    faceError = err;
  }

  let region: Region = { x0: 0, y0: 0, x1: w, y1: h };
  const boxes: Box[] = faces ? faces.flatMap((f) => (f.boundingBox ? [f.boundingBox] : [])) : [];
  if (faces) {
    const only = faces.length === 1 ? boxes[0] : undefined;
    if (only) {
      region = {
        x0: Math.max(0, Math.floor(only.originX)), y0: Math.max(0, Math.floor(only.originY)),
        x1: Math.min(w, Math.ceil(only.originX + only.width)), y1: Math.min(h, Math.ceil(only.originY + only.height)),
      };
      checks.push({ id: "face", ok: true, label: "Face detected" });
    } else {
      checks.push({
        id: "face", ok: false,
        label: faces.length ? `${faces.length} faces found. Use a photo with only you in it.` : "No face found. Face the camera in good light.",
      });
    }
  } else {
    checks.push({ id: "face", ok: null, label: "Face check skipped." });
  }

  const brightness = meanOver(g, w, region);
  const bOk = brightness >= THRESHOLDS.minBrightness && brightness <= THRESHOLDS.maxBrightness;
  checks.push({
    id: "light", ok: bOk,
    label: bOk ? "Good lighting"
      : brightness < THRESHOLDS.minBrightness ? "Too dark. Face a window or a lamp."
        : "Too bright. Move out of direct light.",
  });

  const sharp = laplacianVariance(g, w, region);
  const sOk = sharp >= THRESHOLDS.minSharpness;
  checks.push({
    id: "sharp", ok: sOk,
    label: sOk ? "Sharp and in focus" : "Looks blurry. Hold still or tap to focus.",
  });

  // Unmarked crop for the AI models: only for exactly one face in a usable photo.
  const usable = checks.every((c) => c.ok !== false);
  const faceBox = faces && faces.length === 1 ? (boxes[0] ?? null) : null;
  const faceCanvas = usable && faceBox ? cropFace(img, faceBox, w / img.naturalWidth) : null;

  const only = faces?.[0];
  const landmarks = faceCanvas && faceBox && only ? cropLandmarks(only, faceBox, w, h, w / img.naturalWidth) : null;

  // Draw the face box on the preview (the crop above was taken from the original image first).
  if (boxes.length) {
    ctx.strokeStyle = "#b9684a";
    ctx.lineWidth = Math.max(2, w / 160);
    for (const b of boxes) ctx.strokeRect(b.originX, b.originY, b.width, b.height);
  }

  return { canvas, checks, usable, faceError, faceBox, faceCanvas, landmarks };
}
