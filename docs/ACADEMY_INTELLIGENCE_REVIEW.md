# Calibo Academy Intelligence 2.0 local review

20 December 2026. Branch `feature/academy-intelligence-v2`. Implementation checkpoint `7d3d236` builds on the preserved Antigravity handoff `5ad4f43`, Phase 1 `5998e86`, Phase 0 `a1f5cc1` and baseline `b6ff2ff`. No schema migration or external service was added.

## Review guide

The review session serves the Vite production build and API on [loopback](http://127.0.0.1:5173/login). The configured development database on port 3308 refused connections. The review uses an independent synthetic SQLite fixture. Its ignored private folder holds temporary sign-ins. Keep it out of source control. The disposable MySQL lab ran separately. For a normal development environment use the [setup guide](DEVELOPMENT_HANDOVER.md) with explicit trusted origins and a verified local database.

- Admin can present aggregate charts, return to detailed widgets, inspect submission coverage and search corrections and decisions under Operations. Try the learner and attendance templates, preview validation, completed leave timelines and report filters. Invalid learner sheets create no accounts.
- Trainer can check assigned cohorts, open marking for an incomplete batch and selected date, correct authorized entries and inspect assigned attendance trends. Leave actions depend on existing settings. Search and the assistant use authorized records.
- Learner can view personal attendance, select a heatmap date, review a positive commitment streak and track a leave request. Use the Assistant button to ask suggested questions. No schedules are inferred and no absence allowance is calculated.
- Dashboard widget visibility is saved per account in this browser. Submission reminder sync covers the current academy day. It never writes attendance. The Admin activity feed covers attendance corrections and leave decisions, not a complete system audit.

## Final synthetic evidence

| Check | Result |
| --- | --- |
| Backend, from backend with the virtual environment, `python -m pytest -q` | 43 passed in 45.97 s, including five focused assistant and operations cases |
| `python mysql_lab.py --browser` | 29 passed in 15.38 s on isolated MySQL 8.0.46. All three browser roles passed. The 1,000-learner engine probe used five reads in 850.36 ms. This is a single local measurement. |
| Frontend `tsc -b` and `npm.cmd run build` | Passed. Initial JS 302.48 kB, 94.23 kB gzip. Deferred ApexCharts chunk 575.33 kB triggers a size warning. |
| `npm.cmd test` | Edge workflows passed on SQLite for Admin, Trainer and Learner. Tested role guards, dashboard calculations, assistant, marking, corrections, leave locks, approvals, cancellation, previews, imports, pagination, exports, password change and retry after a deliberately injected 503. |
| Reports | Both staff roles downloaded CSV and XLSX across five modes and generated a browser PDF with a valid signature. Visual pagination across every printer remains unverified. |
| `npm.cmd run scan` | Zero axe violations in 49 tested views using selected WCAG A/AA tags. Manual assistive technology testing remains open. |
| `npm.cmd run capture` | Passed seven viewport widths from 360 to 1920 pixels. 54 local PNGs under `phase3-local/after`, including mobile views and dark dashboards. |
| Running build | Health and login returned HTTP 200. All three synthetic sign-ins reached their dashboards in Edge. |

The FastAPI TestClient dependency emits a deprecation warning. Local verification does not certify production readiness. Keep half-day treatment, incomplete records, calendar versioning, historical access and transfer-day ownership subject to [academy decisions](ATTENDANCE_POLICY_CLARIFICATIONS.md). Review signals are advisory only. Public recovery remains disabled pending a trusted delivery channel. Backup restoration, sustained load and live database cutover were outside this verification.

See [BRD evidence](BRD_COMPLIANCE_MATRIX.md), [API reference](api-spec.md) and [progress](ACADEMY_INTELLIGENCE_PROGRESS.md).
