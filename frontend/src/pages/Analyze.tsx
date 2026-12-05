import { Fragment, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { api, validationErrors } from "../api/client";
import type { Meta, Profile, RecommendResponse } from "../api/types";
import type { Suggestions } from "../ai/skinModel";
import { ErrorState } from "../components/ErrorState";
import { Icon } from "../components/Icon";
import { Skeleton } from "../components/Skeleton";
import { useToast } from "../components/Toast";
import { useMeta } from "../hooks/useMeta";
import { usePageMeta } from "../hooks/usePageTitle";
import { num } from "../lib/format";
import {
  CONCERN_DESC, CONCERN_SHORT, FAMILY_ORDER, FAMILY_SHORT, PRESETS, SENS, SKIN, STEPS,
} from "../lib/labels";
import { AI_KEY, ANSWERS_KEY, readSession, removeSession, writeSession } from "../lib/storage";
import { IngredientPicker } from "./analyze/IngredientPicker";
import { Option } from "./analyze/Option";
import { PhotoStep } from "./analyze/PhotoStep";
import { Results, type AppliedAi } from "./analyze/Results";
import {
  LAST_STEP, MAX_CONCERNS, buildProfile, fromSaved, reducer, stepErrors, toSaved, type SavedAnswers,
} from "./analyze/state";

interface ResultsView { data: RecommendResponse; profile: Profile; avoidNames: string[]; limit: number }

function readApplied(): AppliedAi | null {
  const v = readSession<AppliedAi | null>(AI_KEY);
  return v && typeof v === "object" ? v : null;
}

function Wizard({ meta }: { meta: Meta }) {
  const toast = useToast();
  const [state, dispatch] = useReducer(reducer, undefined, () => ({
    step: 0,
    errors: [] as string[],
    answers: fromSaved(readSession<SavedAnswers>(ANSWERS_KEY), meta),
  }));
  const { step, errors, answers: a } = state;
  const [applied, setApplied] = useState<AppliedAi | null>(readApplied);
  const [view, setView] = useState<ResultsView | null>(null);
  const [busy, setBusy] = useState(false);

  // Save answers to sessionStorage whenever they change (not on first render, like the legacy page).
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    writeSession(ANSWERS_KEY, toSaved(a, meta));
  }, [a, meta]);

  const concernKeys = useMemo(() => Object.keys(meta.concerns), [meta.concerns]);
  const go = (i: number) => dispatch({ type: "go", step: i });

  const submit = async (more: boolean) => {
    const profile = more && view ? view.profile : buildProfile(a, meta);
    const avoidNames = more && view ? view.avoidNames : a.avoid.map(([, n]) => n);
    const limit = more && view ? view.limit + 5 : 5;
    setBusy(true);
    try {
      const data = await api.recommend({ ...profile, limit });
      setView({ data, profile, avoidNames, limit });
      if (!more) window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      const list = validationErrors(err);
      const message = err instanceof Error && err.message ? err.message : "Something went wrong. Please try again.";
      dispatch({ type: "errors", errors: list.length ? list : [message] });
    } finally {
      setBusy(false);
    }
  };

  const next = () => {
    const errs = stepErrors(step, a, meta);
    if (errs.length) return dispatch({ type: "errors", errors: errs });
    if (step < LAST_STEP) { go(step + 1); window.scrollTo({ top: 0, behavior: "smooth" }); } else void submit(false);
  };

  const jump = (target: number) => {
    for (let i = 0; i < target; i++) {
      const errs = stepErrors(i, a, meta);
      if (errs.length) { go(i); dispatch({ type: "errors", errors: errs }); return; }
    }
    go(target);
  };

  const setSens = (value: "low" | "high") => {
    dispatch({ type: "sens", value });
    if (value === "high") toast("Fragrance, essential oils and drying alcohols will be avoided");
  };

  const applySuggestions = (sg: Suggestions): string => {
    const done: AppliedAi = {};
    const notes: string[] = [];
    let addAcne = false;
    if (sg.skin) done.skin = sg.skin;
    if (sg.acne) {
      if (a.concerns.includes("acne")) {
        /* the user already chose it: do not claim it was suggested */
      } else if (a.concerns.length >= MAX_CONCERNS) notes.push("Breakouts was not added because four concerns are already ticked.");
      else { addAcne = true; done.acne = true; }
    }
    dispatch({ type: "applyAi", skin: sg.skin ?? undefined, acne: addAcne });
    const result = Object.keys(done).length ? done : null;
    setApplied(result);
    writeSession(AI_KEY, result);
    if (result) toast("Updated steps 1 and 2 — you can change them.");
    return notes.join(" ");
  };

  const clearPhoto = () => {
    dispatch({ type: "scan", value: {} });
    setApplied(null);
    removeSession(AI_KEY);
    writeSession(ANSWERS_KEY, toSaved(a, meta));
  };

  const concernCount = a.concerns.length;
  const showResults = view !== null;

  return (
    <>
      <section className={`page-hero${showResults ? " hidden" : ""}`} id="intro" style={{ paddingBottom: 28 }}>
        <h1>Let&apos;s find what suits you</h1>
        <p className="lead">Five short steps, about two minutes. Nothing you enter is stored, and no account is needed.</p>
      </section>

      <div className={`wizard${showResults ? " hidden" : ""}`} id="wizard">
        <nav className="stepper" id="stepper" aria-label="Steps">
          {STEPS.map(([t, s], i) => (
            <button type="button" key={t} className={i === step ? "current" : i < step ? "done" : undefined}
              aria-current={i === step ? "step" : undefined} onClick={() => jump(i)}>
              <span className="dot">{i + 1}</span><span>{t}<small>{s}</small></span>
            </button>
          ))}
        </nav>

        <form className="card" id="form" noValidate style={{ padding: 36 }} onSubmit={(e) => e.preventDefault()}>
          <div className="progress" aria-hidden="true"><i id="progress" style={{ width: `${((step + 1) / STEPS.length) * 100}%` }} /></div>

          <section className={`panel${step === 0 ? " active" : ""}`}>
            <span className="eyebrow">Step 1 of 5</span>
            <h2 style={{ marginTop: 10 }}>Your skin</h2>
            <p className="lead">How does your skin usually feel a few hours after washing?</p>
            <div className="panel-section">
              <span className="field-label">Skin type</span>
              <div className="options" id="skin">
                {SKIN.map(([v, t, d]) => (
                  <Option key={v} type="radio" name="skin" value={v} title={t} desc={d} checked={a.skin === v}
                    onChange={() => dispatch({ type: "skin", value: v })} />
                ))}
              </div>
            </div>
            <div className="panel-section">
              <span className="field-label">How easily does your skin react?</span>
              <div className="options" id="sens">
                {SENS.map(([v, t, d]) => (
                  <Option key={v} type="radio" name="sens" value={v} title={t} desc={d} checked={a.sens === v}
                    onChange={() => setSens(v === "high" ? "high" : "low")} />
                ))}
              </div>
              <p className="small subtle" style={{ marginTop: 10 }}>Highly sensitive pre-selects fragrance, essential oils and drying alcohols to avoid in step 4. You can change that.</p>
            </div>
          </section>

          <section className={`panel${step === 1 ? " active" : ""}`}>
            <span className="eyebrow">Step 2 of 5</span>
            <h2 style={{ marginTop: 10 }}>What bothers you most?</h2>
            <p className="lead">Pick up to four. We match each one to ingredients known to target it.</p>
            <div className="options" id="concerns">
              {concernKeys.map((c) => (
                <Option key={c} type="checkbox" name="concern" value={c} title={CONCERN_SHORT[c] ?? c} desc={CONCERN_DESC[c]}
                  checked={a.concerns.includes(c)} disabled={!a.concerns.includes(c) && concernCount >= MAX_CONCERNS}
                  onChange={(on) => dispatch({ type: "concern", value: c, on })} />
              ))}
            </div>
            <p className="small subtle" style={{ marginTop: 12 }} id="concern-count">{concernCount} of 4 selected</p>
          </section>

          <section className={`panel${step === 2 ? " active" : ""}`}>
            <span className="eyebrow">Step 3 of 5</span>
            <h2 style={{ marginTop: 10 }}>What are you shopping for?</h2>
            <p className="lead">Choose a product type and the price range you are comfortable with.</p>
            <div className="panel-section">
              <span className="field-label">Product type</span>
              <div className="options" id="category">
                <Option type="radio" name="category" value="any" title="Any type" desc="Show the best overall"
                  checked={a.category === "any"} onChange={() => dispatch({ type: "category", value: "any" })} />
                {Object.entries(meta.categories).map(([c, n]) => (
                  <Option key={c} type="radio" name="category" value={c} title={c} desc={`${num(n)} products`}
                    checked={a.category === c} onChange={() => dispatch({ type: "category", value: c })} />
                ))}
              </div>
            </div>
            <div className="panel-section">
              <span className="field-label">Budget per product (₹)</span>
              <div className="range-row">
                <label className="prefix"><span className="sr-only">Minimum</span>
                  <input className="input" id="bmin" type="number" min="0" step="50" inputMode="decimal" value={a.bmin}
                    onChange={(e) => dispatch({ type: "budget", bmin: e.target.value })} /></label>
                <label className="prefix"><span className="sr-only">Maximum</span>
                  <input className="input" id="bmax" type="number" min="0" step="50" inputMode="decimal" value={a.bmax}
                    onChange={(e) => dispatch({ type: "budget", bmax: e.target.value })} /></label>
              </div>
              <div className="presets" id="presets">
                {PRESETS.map(([l, lo, hi]) => (
                  <button type="button" className="chip" key={l}
                    onClick={() => dispatch({ type: "budget", bmin: String(lo), bmax: String(hi) })}>{l}</button>
                ))}
              </div>
            </div>
          </section>

          <section className={`panel${step === 3 ? " active" : ""}`}>
            <span className="eyebrow">Step 4 of 5</span>
            <h2 style={{ marginTop: 10 }}>Ingredients</h2>
            <p className="lead">Anything you choose to avoid is a hard rule: products that contain it are never shown.</p>
            <div className="panel-section">
              <span className="field-label">Avoid these ingredient groups</span>
              <div className="options" id="families">
                {FAMILY_ORDER.map((f) => (
                  <Option key={f} type="checkbox" name="family" value={f} title={FAMILY_SHORT[f] ?? f} desc={meta.families[f]}
                    checked={a.families.includes(f)} onChange={(on) => dispatch({ type: "family", value: f, on })} />
                ))}
              </div>
            </div>
            <IngredientPicker id="avoid" label="Specific ingredients you are allergic to"
              placeholder="Search, e.g. linalool, coconut oil" items={a.avoid}
              onAdd={(item) => dispatch({ type: "addIngredient", list: "avoid", item })}
              onRemove={(key) => dispatch({ type: "removeIngredient", list: "avoid", key })} />
            <IngredientPicker id="prefer"
              label={<>Ingredients you would like <span className="subtle" style={{ fontWeight: 400 }}>(optional)</span></>}
              placeholder="Search, e.g. niacinamide, ceramide np" items={a.prefer}
              onAdd={(item) => dispatch({ type: "addIngredient", list: "prefer", item })}
              onRemove={(key) => dispatch({ type: "removeIngredient", list: "prefer", key })} />
          </section>

          <section className={`panel${step === 4 ? " active" : ""}`}>
            <span className="eyebrow">Step 5 of 5, optional</span>
            <h2 style={{ marginTop: 10 }}>AI skin scan</h2>
            <p className="lead">Add a clear, front-facing selfie. Our AI scans your skin and suggests updates to your answers.</p>
            <PhotoStep onApply={applySuggestions} onClear={clearPhoto}
              onScan={(value) => dispatch({ type: "scan", value })} />
          </section>

          <div className="alert" id="errors" role="alert" style={{ marginTop: 20 }}>
            {errors.map((e) => <Fragment key={e}><Icon name="alert" /><span>{e}</span></Fragment>)}
          </div>
          <div className="wizard-nav">
            <button className="btn" type="button" id="back" style={{ visibility: step === 0 ? "hidden" : "visible" }}
              onClick={() => go(Math.max(0, step - 1))}><Icon name="back" /> Back</button>
            <button className="btn btn-primary" type="button" id="next" disabled={busy} onClick={next}>
              {step === LAST_STEP ? "See my results" : "Continue"} <Icon name="arrow" />
            </button>
          </div>
        </form>
      </div>

      <section id="results" className={showResults ? undefined : "hidden"} aria-live="polite" style={{ paddingTop: 40 }}>
        {view ? (
          <Results data={view.data} profile={view.profile} avoidNames={view.avoidNames} applied={applied} busy={busy}
            onEdit={() => { setView(null); go(0); window.scrollTo({ top: 0 }); }}
            onMore={() => void submit(true)} />
        ) : null}
      </section>
    </>
  );
}

export default function Analyze() {
  usePageMeta("Skin analysis — SkinAnalyzer",
    "Answer five short steps and get skincare that respects your budget and ingredient restrictions, with the reasons for every pick.");
  const { data: meta, error, isPending } = useMeta();
  return (
    <main className="container" id="main">
      {meta ? <Wizard meta={meta} /> : (
        <>
          <section className="page-hero"><h1>Let&apos;s find what suits you</h1></section>
          {error ? <ErrorState error={error} /> : isPending ? <Skeleton height={420} /> : null}
        </>
      )}
    </main>
  );
}
