// AI suggestions for skin type and acne from a face crop. Runs in the browser with
// transformers.js and our own int8 ONNX files (frontend/models/). The photo is never uploaded;
// remote model hosts are disabled so only files from this site can be loaded.
//
// Models, licences and accuracy: models/SOURCES.md and report/model_evaluation.md.

const TJS_VERSION = "3.8.1";
const TJS_URL = `https://cdn.jsdelivr.net/npm/@huggingface/transformers@${TJS_VERSION}`;

// Minimum confidence to show a suggestion. Chosen by ml/evaluate_models.py and checked against
// report/model_evaluation.json by a test. `null` means "not evaluated, never suggest".
export const SUGGEST_THRESHOLD_SKIN = null;
export const SUGGEST_THRESHOLD_ACNE = 0.89;

const MODEL_MB = 89; // per model, downloaded once then cached by the browser
const useSkin = SUGGEST_THRESHOLD_SKIN !== null; // a model with no suggestions is not even downloaded
export const MODEL_SIZE_MB = MODEL_MB * (useSkin ? 2 : 1);

const ACNE_NAMES = { "level -1": "Clear skin", "level 0": "Almost clear", "level 1": "Mild acne",
  "level 2": "Moderate acne", "level 3": "Severe acne", "level 4": "Very severe acne" };

let libPromise;
const pipes = {};

function lib() {
  if (!libPromise) {
    libPromise = import(TJS_URL).then((m) => {
      m.env.allowRemoteModels = false;
      m.env.allowLocalModels = true;
      m.env.localModelPath = "/models/";
      return m;
    }).catch((err) => { libPromise = undefined; throw err; });
  }
  return libPromise;
}

function pipe(name) {
  if (!pipes[name]) {
    pipes[name] = lib().then((m) => m.pipeline("image-classification", name, { dtype: "q8" }))
      .catch((err) => { delete pipes[name]; throw err; });
  }
  return pipes[name];
}

/** Start loading both models (call when the user picks a photo). */
export function preload() {
  return Promise.all([useSkin ? pipe("skin-type") : null, pipe("acne")]);
}

/**
 * @param {HTMLCanvasElement} faceCanvas unmarked face crop
 * @returns {{skinType:null|{label:string,score:number,all:object[]},
 *            acne:{label:string,level:number,present:boolean,score:number,all:object[]}}}
 */
export async function analyseSkin(faceCanvas) {
  const { RawImage } = await lib();
  const image = RawImage.fromCanvas(faceCanvas);
  const [skinPipe, acnePipe] = await preload();
  const skinAll = skinPipe ? await skinPipe(image, { top_k: 10 }) : null;
  const acneAll = await acnePipe(image, { top_k: 10 });

  const skin = skinAll?.[0];
  const levelOf = (l) => Number(String(l).match(/-?\d+/)?.[0] ?? 0);
  const pPresent = acneAll.filter((r) => levelOf(r.label) >= 1).reduce((s, r) => s + r.score, 0);
  const top = acneAll[0];
  const present = pPresent >= 0.5;
  return {
    skinType: skin ? { label: skin.label.toLowerCase(), score: skin.score, all: skinAll } : null,
    acne: {
      label: ACNE_NAMES[String(top.label).toLowerCase()] || top.label,
      level: levelOf(top.label),
      present,
      score: present ? pPresent : 1 - pPresent, // confidence in the yes/no call
      all: acneAll,
    },
  };
}
