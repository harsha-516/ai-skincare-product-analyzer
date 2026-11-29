# React migration plan — SkinAnalyzer frontend

Goal: rebuild the vanilla HTML/JS site in `frontend/` as a **React 18 + TypeScript (strict) + Vite** single-page
app with **the same look, the same copy and the same behaviour**, served by the existing FastAPI app on Render.
Nothing in the backend API changes. Users must not notice a difference except cleaner URLs.

Read `CLAUDE.md` first. Its rules still apply (safety filter first, AI suggestions only pre-fill answers, photos never
leave the browser, no inline scripts, https-only links, honest data, no evaluation/accuracy talk in site copy).

Work happens in the worktree `D:\Friends\HArsha\PRJ1\ai-skincare-react` on branch `feature/react-migration`.

## Target stack

| Concern | Choice |
|---|---|
| Build | Vite (latest 6.x or 7.x), `@vitejs/plugin-react` |
| Language | TypeScript, `"strict": true`, `noUncheckedIndexedAccess`, no `any` except at JSON boundaries with a comment |
| Routing | `react-router-dom` v6/v7 (data routers not required; `<BrowserRouter>` + `<Routes>` is fine) |
| Server data | `@tanstack/react-query` v5 (cache `/api/meta` forever per session, retry on failure) |
| Styling | Keep `frontend/assets/css/app.css` **unchanged** as a global stylesheet (moved to `src/styles/app.css`). Same class names so the design is pixel-identical. No Tailwind, no UI kit. |
| Fonts | Self-host Archivo with `@fontsource-variable/archivo` (drops Google Fonts from the CSP) |
| AI / face | `@huggingface/transformers@3.8.1` and `@mediapipe/tasks-vision@0.10.14` installed from npm and bundled (lazy `import()` so they load only on step 5). Their wasm files and the BlazeFace `.tflite` are copied into the build and served from our own origin. |
| Unit tests | Vitest + `@testing-library/react` + `@testing-library/user-event` + jsdom |
| E2E | Playwright (chromium only) against the real FastAPI server serving `frontend/dist` |
| Lint | ESLint flat config (`typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`) + `tsc --noEmit` |

Pin exact versions in `package.json` (no `^`), commit `package-lock.json`, set `"engines": {"node": ">=20"}`.

## Layout

```
frontend/
  index.html                 Vite entry (no inline script, no inline event handlers)
  package.json, package-lock.json, tsconfig.json, vite.config.ts, eslint.config.js, playwright.config.ts
  public/
    models/                  ONNX models, moved with `git mv frontend/models frontend/public/models`
    mediapipe/wasm/          copied from node_modules at build (vite-plugin-static-copy) — not committed
    mediapipe/blaze_face_short_range.tflite   committed (Apache-2.0, add to models/SOURCES.md)
    ort/                     onnxruntime-web wasm copied at build — not committed
  src/
    main.tsx, App.tsx (router + QueryClientProvider + Layout)
    api/client.ts            fetch wrapper (throws ApiError {status, detail}), one function per endpoint
    api/types.ts             TS types for every API response (read backend/app/main.py)
    lib/                     format.ts (money ₹ en-IN, num), labels.ts (CONCERN_SHORT, FAMILY_SHORT, CONCERN_ICON…),
                             safeUrl.ts (https-only guard), storage.ts (try/catch sessionStorage)
    ai/imageCheck.ts         port of assets/js/image-check.js (same THRESHOLDS, same crop, same labels)
    ai/skinModel.ts          port of assets/js/skin-model.js (same SUGGEST_THRESHOLD_* constants and names)
    components/              Icon, Layout (header/footer from ui.js mountChrome), ProductVisual, ProductCard,
                             Price, ShopLinks, FamilyTag, ErrorState, Skeleton, Toast, Ring, …
    pages/                   Home, Analyze (+ analyze/ subfolder for steps, PhotoStep, Results), Products,
                             Product, Ingredients, Ingredient, NotFound
    data/guides.ts           port of guides.js
    styles/app.css
  tests/                     vitest unit/component tests
  e2e/                       playwright specs
  dist/                      build output (gitignored)
frontend_legacy/             the old vanilla site, moved here in phase 1 for reference; deleted in phase 4
```

## Routes

| New path | Old path (must redirect, keeping query) |
|---|---|
| `/` | `/index.html` |
| `/analyze` | `/analyze.html` |
| `/products` (filters in query string, same param names) | `/products.html` |
| `/products/:id` | `/product.html?id=…` |
| `/ingredients` | `/ingredients.html` |
| `/ingredients/:key` (key URL-encoded) | `/ingredient.html?key=…` |
| `*` | NotFound page |

Old-path redirects are done client-side with `<Navigate replace>` routes. Update every internal link.
Set `document.title` per page exactly as today (`… — SkinAnalyzer`).

## Backend changes (backend/app/main.py) — the only Python app change

- `FRONTEND = ROOT / "frontend" / "dist"`.
- Serve `dist/assets/*`, `dist/models/*`, `dist/mediapipe/*`, `dist/ort/*` and other real files as static files.
- SPA fallback: any GET that is not `/api/...` and not an existing file returns `dist/index.html` (status 200),
  so `/products/abc` works on refresh. `/api/...` unknown paths keep returning JSON 404.
- Hashed files under `/assets/` get `Cache-Control: public, max-age=31536000, immutable`; `index.html` keeps `no-cache`.
- If `dist/` is missing, `/` returns a short plain-text 503 "Frontend not built: cd frontend && npm ci && npm run build".
- CSP becomes (remove jsDelivr, Google Fonts and storage.googleapis.com once self-hosted; keep anything still needed
  and say why in a comment):
  `default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; font-src 'self';
  img-src 'self' data: blob: https://cdn.shopify.com; connect-src 'self'; worker-src 'self' blob:;
  object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`
  (`style-src 'unsafe-inline'` stays because React `style={{…}}` props and the design's inline widths need it.)
- Keep all other security headers, body cap, input caps exactly.

## Deploy and CI

- `render.yaml` buildCommand: `pip install -r requirements.txt && cd frontend && npm ci && npm run build`
  (Node is available in Render's Python native environment). Add env `NODE_VERSION` = `20` (or 22).
- `.github/workflows/test.yml`: add `actions/setup-node` (node 22, npm cache on `frontend/package-lock.json`), then
  `npm ci`, `npm run lint`, `npm run typecheck`, `npm test -- --run`, `npm run build` **before** pytest (pytest's
  page tests need `dist/`). Add a Playwright job (`npx playwright install --with-deps chromium`, start uvicorn,
  `npm run e2e`).
- `.gitignore`: `frontend/node_modules/`, `frontend/dist/`, `frontend/public/mediapipe/wasm/`, `frontend/public/ort/`,
  `frontend/test-results/`, `frontend/playwright-report/`.
- npm scripts: `dev` (Vite with `server.proxy` `/api` → `http://localhost:8000`), `build` (`tsc -b && vite build`),
  `preview`, `test` (vitest), `typecheck`, `lint`, `e2e`.

## Behaviour parity checklist (every item must work exactly as in frontend_legacy)

Shared (ui.js): header with nav + "Start your analysis" button, mobile nav, footer with sources line; icons;
`productVisual` (photo, or the generated SVG carton fallback with brand initials when there is no image or it fails to
load — the current `img-failed` capture listener becomes an `onError` state in the component); price with MRP strike
and % off; shop links (official "Buy on {brand} for ₹…" + "Compare on" chips, `target=_blank rel=noopener`, only https
URLs); family tags; error and empty states; toast.

Home: live example preview (calls `/api/recommend` with the example profile, shows best match, INCI with flagged
highlights, legend), meta counts (`data-meta` numbers), concern grid, brand grid, bestseller tabs with race guard
(latest tab wins), FAQ `<details>`, CTA.

Analyze: 5-step wizard with stepper (clickable to visited steps), progress bar, per-step validation messages, Back /
Continue, max 4 concerns (others disabled at 4), budget inputs + presets, sensitivity "high" pre-selects fragrance,
essential oils, drying alcohol (user can untick), ingredient typeahead pickers (debounced `/api/ingredients` search,
keyboard ↑/↓/Enter/Escape, mousedown select, combobox ARIA, chips with remove), avoid/prefer clash error, state saved
to sessionStorage and restored on reload, step 5 photo: drag-and-drop + file input, quality checks list, face preview
canvas, "Remove photo" (clears AI state + sessionStorage key), AI scan card with "Use these suggestions" (never claims
a concern the user already ticked; respects the 4-concern cap), aiRun token race guard; results: headline, summary
tags, AI-confirmed line, funnel bar + legend, result cards (score ring, reasons, warnings, score bars, shop links),
"Show 5 more", "Edit answers", 422 error list, empty state.

Products: filters (brand, category, concern, skin type, max price range, free-from), search box (debounced), sort,
active filter chips (removable), pagination, mobile filter drawer, URL query ↔ state sync (unknown values dropped —
keep the products.js guard), dynamic page title, count line.

Product: breadcrumb, visual, price + variants, tags, key-value facts, where to buy, "Worth knowing" flag notes, concern
bars with evidence, ingredient table (links to ingredient pages, "Key active" tag), notice when no full list,
similar products grid, 404 state.

Ingredients: key-actives guide cards with concern filter chips, searchable/flag-filtered ingredient table with "Show
more" paging and count. Ingredient: detail, functions, flags, pore-clogging rating text, EU restriction, products grid.

Accessibility: one `<h1>` per page, no skipped heading levels (the current fixes), labels for every input, focus
visible, `aria-live` on counts/results, `aria-pressed` on toggle chips. Text copy: copy strings **verbatim** from
frontend_legacy (they were just rewritten; do not reintroduce accuracy/test/evaluation wording).

## Security rules for the React code

- Never use `dangerouslySetInnerHTML`, `innerHTML`, `eval`, `new Function`. (The INCI highlight in the home preview is
  built from React elements.) ESLint rule `react/no-danger` = error and a test greps `src/` for these.
- Every external `href`/`src` goes through `safeUrl` (https only, else omitted).
- No inline `<script>` in `index.html`; no `on…=` attributes in built HTML.
- `allowRemoteModels = false` for transformers.js; set `env.backends.onnx.wasm.wasmPaths = "/ort/"`.

## Python tests to update (backend/tests)

Tests that read `frontend/*.html` or `frontend/assets/js/*.js` (`test_qa_frontend_js.py`, `test_qa_html_css.py`,
`test_security.py`, `test_qa_models.py`, `test_models.py`, `test_qa_api.py`) must be ported, not deleted:
- source-level checks move to the new paths (`frontend/src/**/*.ts(x)`, `frontend/src/styles/app.css`,
  `frontend/public/models/...`), e.g. thresholds in `src/ai/skinModel.ts` still match `report/model_evaluation.json`,
  CROP_MARGIN still 0.15, no `dangerouslySetInnerHTML`, banned copy words still banned;
- page-level checks (`/` returns HTML with the CSP, SPA fallback for `/products/x`, `/api/nope` is JSON 404, hashed
  asset caching) run against `frontend/dist` and are skipped with a clear reason if `dist/` is missing;
- browser behaviour that Python cannot see moves to Vitest/Playwright. Keep the total number of meaningful checks
  at least as high as today (545 pytest).

## Phases and owners

1. **Scaffold + shared (1 Sonnet agent).** Move old site to `frontend_legacy/`, `git mv` models into `public/`, create
   the Vite/TS project, router with all routes and redirects (pages may be stubs), API client + types, all shared
   components, layout, styles, fonts, static-copy of wasm + tflite, FastAPI SPA serving + CSP + caching, render.yaml,
   .gitignore. Done when `npm run build` passes, `uvicorn` serves `/` with header/footer and the stub pages route.
2. **Pages (3 Sonnet agents in parallel, disjoint files).**
   A: `pages/Home*`, `pages/Products*`. B: `pages/Analyze*`, `ai/*`. C: `pages/Product*`, `pages/Ingredient*`,
   `data/guides.ts`. Shared components may be extended only by adding new optional props; report any shared change.
3. **Tests + CI (1 agent) and independent QA review (1 agent) in parallel.** Port pytest checks, add Vitest +
   Playwright suites, CI workflow; reviewer compares every page against frontend_legacy in a real browser and reports
   gaps.
4. **Fix + finish (lead).** Fix reported gaps, delete `frontend_legacy/`, update README/CLAUDE.md, full verification,
   commit as Harsha (no Claude attribution), merge only when the owner asks.

## Definition of done

`npm run lint && npm run typecheck && npm test -- --run && npm run build` pass; `python -m pytest` and `ruff check .`
pass; Playwright e2e passes; every parity item checked in a browser; zero console errors and zero CSP violations on
every page; photo step loads the face detector and the acne model from our own origin; Lighthouse-style sanity: the
first page load does not download transformers.js or MediaPipe (lazy chunks).
