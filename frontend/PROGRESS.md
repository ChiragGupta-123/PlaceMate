# PlaceMate Frontend Progress Log

## Phase F4 — Interview Workspace (Plan)
- Create workspace components under `src/components/features/workspace/`: `CountdownTimer`, `AttemptCounter`, `SubmitConfirmDialog` (G2: Submit-only + Attempt X of 4 confirmation), `MonacoEditorPane` + `LazyMonacoEditor` (`@monaco-editor/react` `4.7.0` via `next/dynamic` `ssr: false`), `ConsoleTabs` (G3: aggregate-only Summary, Hidden Tests status, Performance), and `SplitWorkspace` (keyboard/pointer-resizable left Problem|Conversation + right Editor/Console panes).
- Extend `interviewStore.ts` with `try/catch` code draft autosave (`localStorage`), timer initialization/freeze, and G1 session history recording on load/update/completion.
- Refactor `src/app/interview/[sessionId]/page.tsx` to host `SplitWorkspace` and add Vitest/RTL tests for timer reload persistence, G3 console tabs, G2 confirm dialog, and workspace draft/pane interactions.

### Phase F4 — Summary
- Changed: Added lazy-loaded `@monaco-editor/react@4.7.0`, `SplitWorkspace`, `CountdownTimer` (mode-based `localStorage` start timestamp), `AttemptCounter`, `SubmitConfirmDialog` (Submit-only G2), `ConsoleTabs` (aggregate-only G3), draft autosave, and 4 workspace specs.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (15/15 across 9 files), and `build` (`/interview/[sessionId]` 122 kB First Load JS) all passed.
- Left out: Vertical console resize handle (uses compact tabbed height) and E2E browser Playwright specs (scheduled for F7).

## Phase F5 — Scorecard & Report (Plan)
- Add `@media print` print-hiding utilities in `globals.css` and `ScorecardActions.tsx` for printing (`window.print()`) and downloading sanitized Markdown reports (without hidden tests or rubric weights).
- Enhance `Scorecard.tsx` and `src/app/report/[sessionId]/page.tsx` with verdict tier styling, overall score summary, category progress breakdown, and `"Not scored (technical problem)"` banner.
- Add `src/components/features/report/__tests__/Scorecard.spec.tsx` testing verdict tiers, `code_not_scored`, print, and download actions.

### Phase F5 — Summary
- Changed: Added print CSS hiding `.no-print`/header, `ScorecardActions.tsx` (`buildMarkdownReport`, sanitized `.md` download, `window.print()`), enhanced `Scorecard.tsx` (`Not scored (technical problem)` banner + score/verdict header), updated `report/[sessionId]/page.tsx`, and added `Scorecard.spec.tsx`.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (17/17 across 10 files), and `build` (`/report/[sessionId]` 115 kB First Load JS) all passed.
- Left out: Server-side PDF generation (browser Print to PDF handles export client-side without extra dependencies).

## Phase F3 — Interview Setup (Plan)
- Create `src/components/features/setup/SetupForm.tsx` with TanStack Query health check, accessible validation (`aria-invalid`/`aria-describedby`), preset company chips, clear mode descriptions (`quick_fire` 30m, `standard` 45m, `deep_dive` 60m advisory), and difficulty selection.
- Wire `src/app/setup/page.tsx` to `SetupForm`, routing valid submissions to `/interview/[sessionId]`.
- Add `src/components/features/setup/__tests__/SetupForm.spec.tsx` verifying validation, mode inclusion details, and submit navigation.

### Phase F3 — Summary
- Changed: Created `SetupForm.tsx` (TanStack Query health indicator, inline accessible validation, company/role presets, 30/45/60m advisory mode cards), wired `src/app/setup/page.tsx`, and added `SetupForm.spec.tsx`.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (19/19 across 11 files), and `build` (`/setup` 120 kB First Load JS) all passed.
- Left out: Custom problem-bank pre-selection in setup (server selects problem deterministically by difficulty/turn).

## Phase F2 — Landing Page & Dashboard (Plan)
- Convert `src/app/page.tsx` into a fast static PlaceMate marketing landing page linking to `/setup` and `/dashboard`.
- Implement G1 Dashboard (`ScoreTrendChart.tsx`, `DashboardView.tsx`, `src/app/dashboard/page.tsx`) reading `localStorage` session history via `safeStorage` and hydrating live status/scores via existing `GET /interviews/{id}` and `GET /interviews/{id}/report` queries.
- Add Vitest/RTL tests `LandingPage.spec.tsx` and `DashboardView.spec.tsx`.

### Phase F2 — Summary
- Changed: Converted `src/app/page.tsx` into a lightweight static marketing landing page (`96.2 kB`), implemented `ScoreTrendChart.tsx` and G1 `DashboardView.tsx` (`localStorage` + `GET /interviews/{id}` & `GET /interviews/{id}/report` hydration via TanStack Query), wired `/dashboard`, and added `LandingPage.spec.tsx` + `DashboardView.spec.tsx`.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (22/22 across 13 files), and `build` (`/ 96.2 kB`, `/dashboard 120 kB`) all passed.
- Left out: Server-side session listing (`GET /api/v1/interviews` omitted intentionally per G1 backend constraint).

## Phase F6 — Performance & Polish (Plan)
- Lazy-load `ScoreTrendChart` inside `DashboardView.tsx` via `next/dynamic` with a `Skeleton` placeholder (`LazyScoreTrendChart`), keeping `LazyMonacoEditor` (`ssr: false`) split cleanly on the workspace route.
- Memoize transcript and rubric breakdown list items (`MessageBubble`, `InterviewerMessage`, `SkillBreakdown`) with `React.memo` and wrap `ScoreTrendChart` point computation cleanly to eliminate needless re-renders while streaming.
- Add route-level `loading.tsx` UI across `/dashboard`, `/setup`, and `/report/[sessionId]`; enforce explicit First Load JS route bundle budgets (`shared <= 95 kB`, routes `<= 130 kB`) via Vitest/build output check.

### Phase F6 — Summary
- Changed: Added dynamic `LazyScoreTrendChart`, route-level `loading.tsx` skeletons (`/dashboard`, `/setup`, `/report/[sessionId]`), `React.memo` on `MessageBubble`/`InterviewerMessage`/`SkillBreakdown`, and `ROUTE_BUNDLE_BUDGET_KB` in `constants.ts`.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (22/22 across 13 files), and `build` (shared 87.4 kB, `/ 96.3 kB`, `/dashboard 121 kB`, `/interview/[sessionId] 122 kB`, `/report/[sessionId] 115 kB`, `/setup 114 kB` — all within budget) passed.
- Left out: Live Lighthouse CLI audit (Chrome remote debugging / unapproved `lighthouse` CLI package unavailable offline).

## Phase F7 — Quality, CSP Review & Mocked E2E (Plan)
- Install exact `@playwright/test@1.66.0`, add `"test:e2e": "playwright test"` script, add `playwright.config.ts`, exclude `e2e/**` in `vitest.config.ts`.
- Add HTTP security headers (`Content-Security-Policy` with computed SHA-256 hash of `THEME_INIT_SCRIPT`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`) in `next.config.mjs`.
- Write `frontend/e2e/interview-flow.e2e.ts` (mocked backend Landing -> Setup -> SplitWorkspace Q&A/Submit -> Scorecard -> Dashboard across laptop, tablet, phone) and `cspAndBudget.spec.ts`.
- Author `frontend/README.md` (inside `frontend/` so zero files outside `frontend/` are touched) with setup, test, CSP review, G1/G2/G3, and bundle budget docs.


### Phase F7 — Summary
- Changed: Installed `@playwright/test@1.66.0`, added `test:e2e` and `playwright.config.ts` (`channel: "chrome"`), configured CSP & security headers in `next.config.mjs`, added `e2e/interview-flow.e2e.ts` and `cspAndBudget.spec.ts`, and documented setup/CSP/budgets in `frontend/README.md`.
- Checks: `typecheck` (0), `lint` (0), `test` (8/8), `test:unit` (24/24 across 14 files), `build` (shared 87.4 kB, `/` 96.3 kB, `/setup` 114 kB, `/dashboard` 121 kB, `/interview/[sessionId]` 122 kB, `/report/[sessionId]` 115 kB), and `test:e2e` (1/1 passed) all passed.
- Left out: Per-request dynamic CSP nonce middleware (`output: "standalone"` keeps static prerendering with audited `THEME_INIT_SCRIPT` digest documented), unapproved `@playwright/test` browser binary download (used local Chrome channel), and Lighthouse CLI audit.
