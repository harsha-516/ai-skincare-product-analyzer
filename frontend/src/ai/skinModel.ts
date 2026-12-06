// AI suggestions for skin type and acne from a face crop. Runs in the browser with
// transformers.js and our own int8 ONNX files (public/models/). The photo is never uploaded;
// remote model hosts are disabled so only files from this site can be loaded.
//
// Models and licences: models/SOURCES.md.

import { SKIN_LABELS } from "../lib/labels";

// Minimum confidence to show a suggestion. Chosen by ml/evaluate_models.py and checked against
// report/model_evaluation.json by a test. `null` means "not evaluated, never suggest".
export const SUGGEST_THRESHOLD_SKIN = null;
export const SUGGEST_THRESHOLD_ACNE = 0.89;

const MODEL_MB = 89; // per model, downloaded once then cached by the browser
const useSkin = SUGGEST_THRESHOLD_SKIN !== null; // a model with no suggestions is not even downloaded
export const MODEL_SIZE_MB = MODEL_MB * (useSkin ? 2 : 1);

export const ACNE_NAMES: Record<string, string> = {
  "level -1": "Clear skin", "level 0": "Almost clear", "level 1": "Mild acne",
  "level 2": "Moderate acne", "level 3": "Severe acne", "level 4": "Very severe acne",
};

export interface ClassScore { label: string; score: number }
export interface SkinAnalysis {
  skinType: null | { label: string; score: number; all: ClassScore[] };
  acne: { label: string; level: number; present: boolean; score: number; all: ClassScore[] };
}

export type Classifier = (image: unknown, opts: { top_k: number }) => Promise<ClassScore[]>;
type Lib = typeof import("@huggingface/transformers");

let libPromise: Promise<Lib> | undefined;
const pipes: Record<string, Promise<unknown>> = {};

export function lib(): Promise<Lib> {
  if (!libPromise) {
    libPromise = import("@huggingface/transformers")
      .then((m) => {
        m.env.allowRemoteModels = false;
        m.env.allowLocalModels = true;
        m.env.localModelPath = "/models/";
        const wasm = m.env.backends.onnx.wasm;
        if (wasm) wasm.wasmPaths = "/ort/";
        return m;
      })
      .catch((err: unknown) => {
        libPromise = undefined;
        throw err;
      });
  }
  return libPromise;
}

/** A transformers.js pipeline for one of our own model folders, loaded once and shared. */
export function loadPipeline<T>(name: string, task = "image-classification"): Promise<T> {
  let p = pipes[name] as Promise<T> | undefined;
  if (!p) {
    const create = async (): Promise<T> => {
      const m = await lib();
      // The pipeline() overloads are too large for the type checker; this is the one call we use.
      const make = m.pipeline as unknown as (task: string, model: string, o: object) => Promise<T>;
      return make(task, name, { dtype: "q8" });
    };
    p = create().catch((err: unknown) => {
      delete pipes[name];
      throw err;
    });
    pipes[name] = p;
  }
  return p;
}

const pipe = (name: string): Promise<Classifier> => loadPipeline<Classifier>(name);

/** Start loading the models (call when the user picks a photo). The skin model only if it is in use. */
export function preload(): Promise<[Classifier | null, Classifier]> {
  return Promise.all([useSkin ? pipe("skin-type") : Promise.resolve(null), pipe("acne")]);
}

const levelOf = (l: unknown): number => Number(String(l).match(/-?\d+/)?.[0] ?? 0);

/** Turn raw acne class scores into the yes/no call: P(present) = sum of the level >= 1 classes. */
export function acneFrom(acneAll: ClassScore[]): SkinAnalysis["acne"] {
  const pPresent = acneAll.filter((r) => levelOf(r.label) >= 1).reduce((s, r) => s + r.score, 0);
  const top = acneAll[0];
  const present = pPresent >= 0.5;
  const topLabel = top ? String(top.label) : "level 0";
  return {
    label: ACNE_NAMES[topLabel.toLowerCase()] ?? topLabel,
    level: levelOf(topLabel),
    present,
    score: present ? pPresent : 1 - pPresent, // confidence in the yes/no call
    all: acneAll,
  };
}

export async function analyseSkin(faceCanvas: HTMLCanvasElement): Promise<SkinAnalysis> {
  const { RawImage } = await lib();
  const image = RawImage.fromCanvas(faceCanvas);
  const [skinPipe, acnePipe] = await preload();
  const skinAll = skinPipe ? await skinPipe(image, { top_k: 10 }) : null;
  const acneAll = await acnePipe(image, { top_k: 10 });
  const skin = skinAll?.[0];
  return {
    skinType: skin && skinAll ? { label: skin.label.toLowerCase(), score: skin.score, all: skinAll } : null,
    acne: acneFrom(acneAll),
  };
}

export interface Suggestions { skin: string | null; acneText: string | null; acne: boolean }

export const pct = (x: number): string => `${Math.round(x * 100)}% confidence`;

/** What to show for a model result: only suggestions at or above their evaluated threshold. */
export function suggestionsFrom(
  ai: SkinAnalysis,
  thresholds: { skin: number | null; acne: number | null } = { skin: SUGGEST_THRESHOLD_SKIN, acne: SUGGEST_THRESHOLD_ACNE },
): Suggestions {
  const skinOk = !!ai.skinType && thresholds.skin !== null && ai.skinType.score >= thresholds.skin
    && SKIN_LABELS.includes(ai.skinType.label);
  const acneOk = thresholds.acne !== null && ai.acne.present && ai.acne.score >= thresholds.acne;
  return {
    skin: skinOk && ai.skinType ? ai.skinType.label : null,
    acneText: acneOk ? `${ai.acne.label} (${pct(ai.acne.score)})` : null,
    acne: acneOk && ai.acne.level >= 1,
  };
}
