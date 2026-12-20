# Increment 1 completion report

20 December 2026 ? feature/academy-intelligence-v2 ? b11a68c6b4e60c26012be8845ba44cb71fddeacc

## Decision

All four original Priority 0 access and recovery findings are contained in tested scenarios. [Security review](SECURITY_REVIEW.md) maps each cause to code, evidence, policy and residual risk. Self-service recovery remains disabled because no trustworthy delivery channel exists. Use synthetic data only. No production readiness claim.

## Behavior changes

- Login failures including disabled accounts return generic 401. Missing, expired, malformed, previously issued unstamped and stale password-bound JWTs require sign-in. Password change replaces the caller's token and invalidates previous sessions. Throttled requests receive 429.
- POST /api/auth/forgot-password gives identical guidance for valid known and unknown email addresses. POST /api/auth/reset-password returns 403 for valid requests outside the isolated delivery test. The UI offers administrator guidance. Tests alone inject a private in-memory callback. No email is sent.
- Trainer batch history returns only the currently authorized learner link. Individual reports reject other learners for learner callers. Trainers see only authorized membership dates, including CSV and Excel. Removed and future assignments do not grant trainer access. Out-of-scope individual objects are denied or absent. See the temporary historical rule in the review.
- Attendance import requires a batch name and learner code or email. If both identifiers are supplied both must match. Unknown, unauthorized and mismatched pairs share a generic row denial. A denied row aborts the import. Learner import no longer supplies a default password. Invalid request bodies omit raw inputs.
- No schema change, migration, live credential rotation or database cleanup. Existing users.reset_token can hold the 64-character digest. Legacy reset values cannot be redeemed publicly. Rotate inherited credentials and clear legacy reset state under an approved maintenance procedure before enabling trusted delivery.

## Execution evidence

|Check|Audit baseline|Increment 1|
|---|---|---|
|backend virtualenv python -m pytest -q|5 passed|15 passed in 23.59 seconds including 10 new security tests. One existing Starlette TestClient/httpx deprecation warning.|
|frontend tsc --noEmit and production Vite build|Passed|Passed. Vite 6.4.6 built 7,035 modules in 9.22 seconds to isolated node_modules/.inc1-dist.|
|Entry JavaScript / gzip|294.25 / 92.10 kB|294.26 / 92.11 kB, each up 0.01 kB|
|Total JavaScript|1,006,069 bytes|1,005,072 bytes across 37 files, down 997 bytes|
|Deferred chart / CSS|575.33 / 784.64 kB|Unchanged. Existing Vite chunk warning remains.|
|npm.cmd test in frontend|Passed|Passed all three role flows. Auth assertions updated for disabled self-service recovery.|
|Axe checks|32 results, zero reported violations|32 results, zero reported violations with configured tags. No formal accessibility certification.|
|Responsive capture|No fresh seven-size baseline in audit|Passed existing overflow, calendar and marking assertions. 37 temporary PNG outputs including mobile samples.|

The backend suite uses temporary SQLite and dependency overrides. The trainer fixture explicitly starts with its batch to support dated marking. Browser tests use a private temporary SQLite seed with disposable credentials and loopback Vite/API servers. Scan and capture ran with temporary copies of browser.mjs redirecting output only, preserving previous local evidence. Layouts covered 1920?1080, 1440?900, 1280?800, 1024?768, 768?1024, 390?844 and 360?800. These checks include theme and dark chart assertions. Layout and axe checks ran before the final spreadsheet parser and individual parameter validation changes. Backend and three-role browser workflows passed again after those changes.

- Admin browser checks include batch creation, keyboard dialog behavior, search, pagination, both imports, templates, five report modes with two download formats, approval toggle, password change, retry, sign-out and recovery guidance.
- Trainer checks include dashboard, attachment, decision, attendance marking and correction, approved lock, non-working day, reporting and disabled review.
- Learner checks include dashboard, calendar, leave upload, tracking and cancellation. All roles exercise theme, palette and client guards.
- Access testing includes a direct unauthenticated request for every protected OpenAPI operation, ownership and role denials, old and removed assignment data, manipulated IDs and filters, cross-batch markers in parsed downloads, rejected mixed imports and unchanged stored records. Detailed cases are in the security review.
- No isolated MySQL execution, API latency benchmark, load test, external mail delivery, manual assistive technology certification or full production security verification. The extra authorization queries may affect latency. Measure against MySQL before rollout.

## Files and traceability

New implementation files are backend/app/services/access.py, backend/app/services/sheets.py, backend/tests/conftest.py and backend/tests/test_security.py. Updated backend/.env.example, backend/app/{config,database,deps,main,security,seed}.py, services/common.py, routers/{admin,attendance,auth,leaves,notifications,reports}.py and backend/tests/test_attendance_system.py. Updated frontend/src/pages/common/{ChangePasswordPage,ForgotPasswordPage}.tsx, frontend/verify.py and frontend/workflows.mjs. No dashboard, branding, navigation or dependency changes.

New reports are SECURITY_REVIEW.md and INCREMENT_1_REPORT.md. Updated README.md, docs/api-spec.md and the three prior local audit files. The [matrix](BRD_COMPLIANCE_MATRIX.md) retains 65 entries. FR-02 and FR-17 move from incorrect to partial. Seven functions remain incorrect, eight partial and five implemented with incomplete verification. None is fully verified. BR-13 awaits mentor clarification.

Origin was fetched before editing. Both fetched branches matched b11a68c. No overlapping tracked modifications or unresolved conflicts. All changes remain local and unstaged. The prior audit documents and internal DOCX remain untracked. No commit, push, merge or history rewrite.

## Approval gate

Confirm trainer historical visibility, timezone and transfer boundaries, recovery channel and handling of existing credentials. Next recommended increment is isolated MySQL verification, schema and migration comparison, concurrency fixtures and rollback planning. Keep attendance correction-window parity, non-working days, active eligibility across leave sync, overlapping decisions, admin leave provenance, transactional audit coverage and reporting arithmetic on the subsequent roadmap. No further implementation is included.
