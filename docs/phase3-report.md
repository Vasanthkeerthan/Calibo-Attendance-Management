# Calibo AI Academy frontend redesign

Local branch `feature/academy-frontend-phase3` starts at `261ea3c`. The initial status showed only the untracked Stitch directory. No commits, push, deployment, backend code changes or schema changes were made.

## Screens and interaction

The [implementation checklist](redesign.md) maps 22 named routes and the shared navigation, notification and import flows. The Admin flagship and matching Trainer and Learner references guided the dashboards. The final management designs informed the shared tables, summary strips, forms and mobile layouts. All use the existing React routes, Tabler, Tabler icons and live REST services.

- Admin retains all eight KPIs. Attendance covers the inclusive period from 30 days ago through today. Present Today includes Late. Daily trend separates Present, Late, Absent and On Leave. The API skips dates without rows in its ten-date window. Sparklines and comparisons use only returned dates. The batch chart covers all returned batches and the active table filters by status.
- Trainer marking uses the sheet’s lock flags and policy. Corrections to existing records are allowed from today back through the configured number of days, inclusive. The server separately validates new marks, assignment dates, non-working dates and approved leaves. Trainer decision controls follow the dashboard permission flag.
- Learners see attended and countable days separately from the recorded-outcome donut. Month is a categorical attendance heatmap with compact text keys. Agenda exposes holiday names and remarks. Alerts use actual records. There is no configured attendance threshold in the API.
- Navigation search, quick actions, responsive drawer and shortcuts share one role-specific list. Theme, sidebar and calendar choices persist locally. Native dialogs handle focus, Escape and focus return. Search and pagination operate on received rows. Exports use report filters, independent of the on-screen text search.
- The design system uses self-hosted Latin variable fonts, Tabler fallbacks, theme tokens, SVG progress rings, mouse-only tilt up to four degrees per axis and reduced-motion rules. Charts load on demand and include expanded views and accessible value tables.

## Verification

| Check | Result |
|---|---|
| Backend pytest before and after | 5 passed, 1 warning in each run |
| Production build before and after | Passed. The deferred ApexCharts chunk still triggers Vite’s 500 kB warning |
| Production smoke test | Three synthetic role logins loaded charts. No demo buttons in the production UI |
| Edge workflow suite | Passed on a temporary SQLite fixture with a separate upload directory and signing secret |
| Responsive capture | 32 views at all seven requested sizes, 224 page-width checks. No page overflow, calendar cell overflow, trainer sheet horizontal scrolling, unexpected HTTP errors or console errors reported in the final capture |
| Accessibility | No violations reported by axe-core on 32 desktop views under the selected WCAG A/AA tags through 2.2. Keyboard checks covered command search, dialog focus containment, Escape and focus return. Dark dashboard chart text was checked separately |

The workflow suite exercised role redirects, dashboard values, charts, theme persistence, mobile navigation, leave upload and download, trainer approval and policy disablement, pending cancellation, attendance submission and audited correction flow, leave locks and Sundays, batch creation, search, pagination, both CSV imports and template downloads. It downloaded nonempty CSV and Excel files for five report modes in both authorized roles. It also exercised profiles, password change, development recovery, sign-out, session guards and a deliberately injected dashboard 503 with retry.

Testing used headless Microsoft Edge on Windows. The seven sizes were 1920×1080, 1440×900, 1280×800, 1024×768, 768×1024, 390×844 and 360×800. Automated checks do not establish WCAG compliance. Physical touch devices, screen readers, cross-browser rendering, every management mutation and detailed export content were outside this verification pass. MySQL integration was not rerun. The original browser capture logged one resource 404. The redesigned capture was clean.

### Build measurements

Vite output in decimal kB. Entry sizes exclude route modules and fonts.

| Asset | Baseline | Redesigned |
|---|---:|---:|
| Entry JavaScript | 1,188.91 | 294.50 |
| Entry JavaScript gzip | 329.85 | 92.02 |
| All JavaScript, uncompressed | 1,188.91 | 1,004.93 |
| CSS | 764.92 | 782.17 |
| CSS gzip | 95.51 | 100.44 |

The new build includes 112 kB of local fonts and a deferred 575.33 kB ApexCharts chunk. These are artifact sizes. No field latency or real-user speed measurement was made.

## Local review

Open the local screenshot gallery at `phase3-local/index.html` in the original workspace. It contains 29 paired baseline and redesigned views plus eight additional mobile or dark views. Baseline and redesigned screenshots use synthetic accounts. The gallery, raw Stitch sources, database and screenshot files are ignored by Git. The original Phase 2 audit remains in `ui-ux-reference`.

Use the README setup with an isolated development database, FastAPI on port 8000 and Vite on port 5173. From `frontend` run `npm ci`, then `npm run dev` and open [local sign-in](http://localhost:5173/login). Use a synthetic local account. The test harness generates separate temporary passwords.

Run `npm run build` for production assets. On Windows with Edge and the backend virtual environment installed, run `npm test`, `npm run capture` and `npm run scan` separately. Each starts temporary local services and disposes of its database and uploads. Capture and scan results go under `phase3-local`. For backend regression tests, run `.\.venv\Scripts\python.exe -m pytest -q` from `backend`.

## Files and follow-up

Changed files include the frontend package manifest and lockfile, index, entry point, router, all page modules, Layout, ApexChart and the existing styles. New code includes `src/api/dashboard.ts`, `components/Access.tsx`, `Overview.tsx`, `Records.tsx`, `Workspace.tsx`, `styles/system.css`, Vite typings and the browser harness in `verify.py`, `browser.mjs` and `workflows.mjs`. Documentation, API period wording and Git exclusions were updated. Original contributor history is unchanged.

Before production, the backend needs a recovery flow that delivers reset secrets out of band and uses uniform responses. The current demo API returns a reset value and can reveal account existence. Development login shortcuts have been removed, but seeded credentials and default import passwords still require server-side remediation. JWT storage remains in localStorage under the existing contract. Review session storage, server-side invalidation, rate limiting and deployment host restrictions before release.

History and audit remain capped at 500 and 200 rows. Complete totals and stable server pagination need API support. Global database search, cross-device preferences, authoritative marking completeness and configurable threshold warnings also require backend support. No fabricated trends, predictions or new business rules were added.
