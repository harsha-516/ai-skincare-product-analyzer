import { useEffect, useRef, useState, type DragEvent } from "react";
import { checkPhoto, loadImage, type PhotoResult } from "../../ai/imageCheck";
import {
  CONCERN_COLOURS, analyseConcerns, drawDetections, preloadConcernModels, type ConcernFinding, type ConcernScan,
  type ScanConcern,
} from "../../ai/skinConcerns";
import {
  SUGGEST_THRESHOLD_ACNE, analyseSkin, pct, preload, suggestionsFrom, type SkinAnalysis, type Suggestions,
} from "../../ai/skinModel";
import { Icon } from "../../components/Icon";

type PhotoState =
  | { kind: "idle" }
  | { kind: "checking" }
  | { kind: "error" }
  | { kind: "done"; result: PhotoResult };

type AiState =
  | { kind: "idle" }
  | { kind: "preparing" }
  | { kind: "scanning" }
  | { kind: "failed" }
  | { kind: "ready"; ai: SkinAnalysis };

type ConcernState =
  | { kind: "idle" }
  | { kind: "scanning" }
  | { kind: "failed" }
  | { kind: "ready"; id: number; scan: ConcernScan; face: HTMLCanvasElement };

function Notice({ icon, children }: { icon: string; children: string }) {
  return <div className="notice"><Icon name={icon} /><span>{children}</span></div>;
}

function AiCard({ ai, onApply }: { ai: SkinAnalysis; onApply: (sg: Suggestions) => string }) {
  const [note, setNote] = useState("");
  const sg = suggestionsFrom(ai);
  const skinLine = sg.skin && ai.skinType ? `Looks ${sg.skin} (${pct(ai.skinType.score)})` : "Based on your skin profile from step 1.";
  const clear = SUGGEST_THRESHOLD_ACNE !== null && !ai.acne.present && ai.acne.score >= SUGGEST_THRESHOLD_ACNE;
  const acneLine = sg.acneText ?? (clear ? "No visible breakouts detected." : "No clear signs of breakouts. Your answers in step 2 are used.");
  const can = sg.skin || sg.acne;
  const acneOk = !!sg.acneText || clear;
  return (
    <div className="card" style={{ padding: 18, marginTop: 14 }} id="ai-card">
      <h3>AI skin scan results</h3>
      <ul className="checks">
        <li><Icon name={sg.skin ? "check" : "info"} className={sg.skin ? "ok" : "na"} /><span><strong>Skin type:</strong> {skinLine}</span></li>
        <li><Icon name={acneOk ? "check" : "info"} className={acneOk ? "ok" : "na"} /><span><strong>Acne:</strong> {acneLine}</span></li>
      </ul>
      {can ? <button type="button" className="btn btn-primary btn-sm" id="ai-apply" onClick={() => setNote(onApply(sg))}>Use these suggestions</button> : null}
      <p className="xs subtle" id="ai-note" style={{ marginTop: 10 }}>{note}</p>
    </div>
  );
}

const SELF_REPORTED = 0.5;
const SCAN_NAMES: Record<ScanConcern, string> = {
  dark_spots: "Dark spots or pigmentation", dark_circles: "Dark circles or eye bags",
  redness: "Redness", pores: "Enlarged pores or blackheads", ageing: "Wrinkles or fine lines",
  acne: "Spots, whiteheads or acne",
};

function describe(x: ConcernFinding): string {
  if (!x.found) return "not found";
  const where = x.count ? `found in ${x.count} area${x.count === 1 ? "" : "s"}` : "found";
  return `${where} (${pct(x.score)})`;
}

function ConcernCard({ scan, face, onUse }: {
  scan: ConcernScan; face: HTMLCanvasElement; onUse: (scan: Record<string, number>) => void;
}) {
  // Concerns whose tick the user changed: found ones start ticked, the rest unticked.
  const [changed, setChanged] = useState<string[]>([]);
  const [used, setUsed] = useState(false);
  const preview = useRef<HTMLDivElement>(null);
  useEffect(() => {
    preview.current?.replaceChildren(drawDetections(face, scan.detections));
  }, [face, scan]);
  const ticked = (x: ConcernFinding) => x.found !== changed.includes(x.concern);
  const picked = scan.findings.filter(ticked);
  const toggle = (c: string) => {
    setChanged(changed.includes(c) ? changed.filter((x) => x !== c) : [...changed, c]);
    setUsed(false);
    onUse({});
  };
  const use = () => {
    // A sign the user ticked that the models missed counts as medium strength.
    onUse(Object.fromEntries(picked.map((x) => [x.concern, x.found ? x.score : SELF_REPORTED])));
    setUsed(true);
  };
  return (
    <div className="card" style={{ padding: 18, marginTop: 14 }} id="concern-card">
      <h3>Skin signs in your photo</h3>
      <p className="small muted">We checked your whole face for these signs and outlined what we found. The check can miss things or mark the wrong spot. Tick anything you can see yourself.</p>
      <div className="concern-scan">
        <div className="concern-preview" ref={preview} />
        <ul className="checks">
          {scan.findings.map((x) => (
            <li key={x.concern}>
              <label>
                <input type="checkbox" checked={ticked(x)} onChange={() => toggle(x.concern)} />{" "}
                <span className="swatch" style={{ borderColor: CONCERN_COLOURS[x.concern] }} aria-hidden="true" />
                <strong>{SCAN_NAMES[x.concern]}:</strong> {describe(x)}
              </label>
            </li>
          ))}
        </ul>
      </div>
      <button type="button" className="btn btn-primary btn-sm" id="scan-apply" disabled={!picked.length} onClick={use}>Add to my recommendations</button>
      <p className="xs subtle" style={{ marginTop: 10 }} role="status">
        {used ? "Added. Your results will use these together with your answers. " : ""}
        Lighting, makeup and glasses can mislead the check. Untick anything that looks wrong.
      </p>
    </div>
  );
}

/** Step 5: photo drop zone, quality checks, face preview, and the optional AI scan. The photo never leaves the browser. */
export function PhotoStep({ onApply, onClear, onScan }: {
  onScan: (scan: Record<string, number>) => void; // confirmed photo findings, {} to withdraw them
  onApply: (sg: Suggestions) => string; // returns a note for the user, "" when none
  onClear: () => void;
}) {
  const [photo, setPhoto] = useState<PhotoState>({ kind: "idle" });
  const [ai, setAi] = useState<AiState>({ kind: "idle" });
  const [concerns, setConcerns] = useState<ConcernState>({ kind: "idle" });
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const canvasBox = useRef<HTMLDivElement>(null);
  const aiRun = useRef(0); // bumped when the photo changes, so a slow result never lands in a newer photo's card
  const photoRun = useRef(0);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  useEffect(() => {
    if (photo.kind === "done") canvasBox.current?.replaceChildren(photo.result.canvas);
  }, [photo]);

  const runAI = async (res: PhotoResult) => {
    const my = ++aiRun.current;
    const stale = () => my !== aiRun.current || !mounted.current;
    setAi({ kind: "preparing" });
    try {
      await preload();
      if (stale()) return;
      setAi({ kind: "scanning" });
      if (!res.faceCanvas) return;
      const result = await analyseSkin(res.faceCanvas);
      if (stale()) return;
      setAi({ kind: "ready", ai: result });
    } catch (err) {
      console.warn("AI model failed", err);
      if (stale()) return;
      setAi({ kind: "failed" });
    }
  };

  const runConcerns = async (face: HTMLCanvasElement, id: number) => {
    const stale = () => id !== photoRun.current || !mounted.current;
    setConcerns({ kind: "scanning" });
    try {
      await preloadConcernModels();
      if (stale()) return;
      const scan = await analyseConcerns(face);
      if (stale()) return;
      setConcerns({ kind: "ready", id, scan, face });
    } catch (err) {
      console.warn("Skin-sign models failed", err);
      if (stale()) return;
      setConcerns({ kind: "failed" });
    }
  };

  const handleFile = async (file: File | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    aiRun.current++;
    const my = ++photoRun.current;
    setAi({ kind: "idle" });
    setConcerns({ kind: "idle" });
    onScan({});
    setPhoto({ kind: "checking" });
    try {
      const result = await checkPhoto(await loadImage(file));
      if (my !== photoRun.current || !mounted.current) return;
      setPhoto({ kind: "done", result });
      if (result.faceCanvas) {
        void runAI(result);
        void runConcerns(result.faceCanvas, my);
      }
    } catch {
      if (my !== photoRun.current || !mounted.current) return;
      setPhoto({ kind: "error" });
    }
  };

  const clear = () => {
    aiRun.current++;
    photoRun.current++;
    setPhoto({ kind: "idle" });
    setAi({ kind: "idle" });
    setConcerns({ kind: "idle" });
    if (input.current) input.current.value = "";
    onClear();
  };

  const onDrop = (e: DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    setDrag(false);
    void handleFile(e.dataTransfer.files[0]);
  };

  return (
    <>
      <label className={`drop${drag ? " drag" : ""}`} id="drop"
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}>
        <input type="file" id="photo" accept="image/*" className="sr-only" ref={input}
          onChange={(e) => void handleFile(e.target.files?.[0])} />
        <span className="icon-badge"><Icon name="camera" /></span>
        <strong>Upload a selfie or drag it here</strong>
        <span className="small muted">JPG or PNG. <b>Your photo stays on this device and is never uploaded.</b></span>
      </label>
      <div id="photo-out" style={{ marginTop: 18 }}>
        {photo.kind === "checking" ? <Notice icon="camera">Checking your photo…</Notice> : null}
        {photo.kind === "error" ? (
          <div className="alert"><Icon name="alert" /><span>That file could not be read as an image.</span></div>
        ) : null}
        {photo.kind === "done" ? (
          <>
            <div className="card card-soft photo-result" style={{ padding: 18 }}>
              <div id="photo-canvas" ref={canvasBox} />
              <div className="stack">
                <h3>{photo.result.usable ? "Your photo looks good" : "Try a different photo"}</h3>
                <ul className="checks">
                  {photo.result.checks.map((c) => (
                    <li key={c.id}>
                      <Icon name={c.ok === null ? "info" : c.ok ? "check" : "x"} className={c.ok === null ? "na" : c.ok ? "ok" : "bad"} />
                      <span>{c.label}</span>
                    </li>
                  ))}
                </ul>
                <button type="button" className="btn btn-sm" id="photo-clear" onClick={clear}><Icon name="x" /> Remove photo</button>
              </div>
            </div>
            <div id="ai-out">
              {ai.kind === "preparing" ? <Notice icon="camera">Preparing AI skin scan (the first time can take a minute)…</Notice> : null}
              {ai.kind === "scanning" ? <Notice icon="camera">Scanning your skin…</Notice> : null}
              {ai.kind === "failed" ? <Notice icon="info">AI skin scan isn&apos;t available right now. Your answers will be used.</Notice> : null}
              {ai.kind === "ready" ? <AiCard ai={ai.ai} onApply={onApply} /> : null}
            </div>
            <div id="concern-out">
              {concerns.kind === "scanning" ? <Notice icon="camera">Checking your whole face for dark spots, dark circles, redness, pores and wrinkles…</Notice> : null}
              {concerns.kind === "failed" ? <Notice icon="info">The skin-sign check isn&apos;t available right now. Your answers will be used.</Notice> : null}
              {concerns.kind === "ready" ? <ConcernCard key={concerns.id} scan={concerns.scan} face={concerns.face} onUse={onScan} /> : null}
            </div>
          </>
        ) : null}
      </div>
      <div className="notice notice-privacy" style={{ marginTop: 18 }}>
        <Icon name="lock" />
        <span>Your photo is analysed privately on this device and never uploaded. AI suggestions are only applied when you confirm them. This step is optional.</span>
      </div>
    </>
  );
}
