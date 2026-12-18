# PlaceMate Frontend (Next.js)

PlaceMate's web application provides the landing overview (`/`), candidate dashboard (`/dashboard`), guided session setup (`/setup`), resizable split-pane interview workspace (`/interview/[sessionId]`), and printable hiring scorecard (`/report/[sessionId]`).

## Tech Stack & Design System

- **Framework:** Next.js 14 App Router (`output: "standalone"`), React 18, strict TypeScript (`tsc --noEmit`)
- **Styling & Theme:** Tailwind CSS backed by light/dark CSS custom properties (`#0B6E6E` primary teal, `#0F172A` ink, `#F4F6F8` canvas), `tabular-nums` metrics, and `prefers-reduced-motion` support
- **State:** `@tanstack/react-query` for API state, `zustand` for theme persistence, and Context + `useReducer` for live SSE transcript and draft synchronization
- **Code Editor:** `@monaco-editor/react` loaded dynamically (`ssr: false`) with theme sync, `Ctrl+Enter` submit shortcut, `localStorage` draft autosave, and plain-text fallback

## Key Product Decisions & Constraints

- **G1 — Browser-side Dashboard History:** Past session summaries are cached safely inside `try/catch` `localStorage` helpers (`src/lib/storage/safeStorage.ts`) and rehydrated against `GET /api/v1/interviews/{id}` and `GET /api/v1/interviews/{id}/report` without changing backend endpoints.
- **G2 — Submit-Only Confirmation:** Every code submission hits `POST /api/v1/interviews/{id}/stream/code`, runs the full sandbox suite, and consumes one of `MAX_EXECUTION_ATTEMPTS = 4`. The UI shows **Attempt X of 4** and requires confirmation before submitting. *(A future uncounted dry-run endpoint for public-only checks is intentionally deferred to backend roadmap.)*
- **G3 — Aggregate Console Only:** Console tabs render aggregate pass counts, `perf_ok`, CPU time, memory, and `"Not scored (technical problem)"` status without per-test rows or private test inputs.
- **Advisory Client-Side Timer:** Countdown durations (`quick_fire = 1800s`, `standard = 2700s`, `deep_dive = 3600s`) are stored per session (`placemate_timer_<sessionId>`) so reloads preserve pacing. They are client-side advisory aids only; the backend enforces turn counts rather than wall-clock limits.

## Scripts (`cd frontend`)

```bash
npm install
npm run dev          # Start local dev server on http://localhost:3000
npm run typecheck    # Run strict TypeScript check (tsc --noEmit)
npm run lint         # Run ESLint (next/core-web-vitals + react/no-danger)
npm test             # Run Node.js API & SSE client unit suite (node:test)
npm run test:unit    # Run Vitest + React Testing Library component tests
npm run test:e2e     # Run Playwright mocked E2E flow (port 3100)
npm run build        # Build standalone production bundle
```

## Security Headers (CSP Review)

[next.config.mjs](./next.config.mjs) configures `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, and `Content-Security-Policy` with `default-src 'self'`, `base-uri 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, and `form-action 'self'`. `'unsafe-eval'` is strictly limited to `NODE_ENV !== "production"` (for Next.js dev Fast Refresh). Because static App Router pages emit un-hashed `self.__next_f` inline hydration scripts—and CSP Level 2+ ignores `'unsafe-inline'` if any `'sha256-...'` hash is listed in `script-src`—[next.config.mjs](./next.config.mjs) documents the audited SHA-256 digest of `THEME_INIT_SCRIPT` while keeping `'unsafe-inline'` until dynamic per-request nonce middleware is enabled.

## Route First Load JS Budgets

Target budgets enforced in `ROUTE_BUNDLE_BUDGET_KB` ([constants.ts](./src/lib/constants.ts)):

- Shared chunks: `<= 95 kB`
- `/`: `<= 105 kB`
- `/setup`: `<= 125 kB`
- `/dashboard`: `<= 130 kB`
- `/interview/[sessionId]` *(excluding lazy Monaco runtime)*: `<= 130 kB`
- `/report/[sessionId]`: `<= 125 kB`
