# Academy compliance audit • 20 December 2026

## Increment 3 disposition

[Calculation evidence](INCREMENT_3_REPORT.md) supersedes prior attendance findings. Of 20 functions, 15 are partial and five implemented with incomplete verification. No entire function has full verification. Eligible dates and leave exclusions now reconcile across readers. Open issues include half days, pending and missing marks, effective calendars, trainer cutoffs, inactive history, aggregation approval and materialized exports. See [mentor decisions](ATTENDANCE_POLICY_CLARIFICATIONS.md). Earlier findings below are retained for comparison.

## Increment 2 disposition

The [MySQL report](MYSQL_INTEGRATION_REPORT.md) supersedes earlier gaps on database testing, concurrent transitions, transfer collisions and audit coverage. Four functions remain incorrect (FR-03/15/16/18), eleven partial and five implemented without full verification. The principal remaining accuracy issue is inconsistent eligible learner-days across readers. Rehearse operational backup restoration and multi-batch load separately. No legacy data was inspected or silently repaired.

## Earlier record

## Increment 1 disposition

The original audit below is retained as baseline evidence. [Security review](SECURITY_REVIEW.md) supersedes its reset, historical scope, import authorization and configuration findings. Public recovery is disabled. Current assignment and date checks now apply to trainer data. FR-02 and FR-17 move to partial. Seven FRs remain incorrect, eight partial and five implemented without complete verification. Remaining blockers include concurrent writes, dated eligibility, leave linkage and report arithmetic.

## Original audit baseline

**Decision requested** — approve remediation planning in [the roadmap](IMPLEMENTATION_ROADMAP.md). Keep the system isolated with synthetic data. [Traceability](BRD_COMPLIANCE_MATRIX.md) covers all 20 functions, eight quality requirements, 18 rules, five use cases and 14 acceptance criteria. Of the 20 functions, nine have incorrect behavior, six are partial and five have implementation evidence short of full verification. None is entirely absent.

## Authority and collaboration

Read the complete body including all table cells, examples and sections 1–17 of the local Calibo_AI_Academy_Attendance&Leavetracking.docx. SHA-256 601C975DAC07A70F47586C033964C311E1FC6B583471852FAB6C6A5275A089CC. Word metadata reports 22 pages and XML contains 21 saved rendered breaks. The brief says 24. Layout may vary. Confirm the revision before sign-off if a separate edition exists. No missing numbered section or count discrepancy found. This report paraphrases requirements and leaves the internal source untracked.

Origin https://github.com/Vasanthkeerthan/Calibo-Attendance-Management.git fetched successfully. Local main, starting feature/academy-frontend-phase3 and both corresponding remote tips matched b11a68c6b4e60c26012be8845ba44cb71fddeacc. Created feature/academy-intelligence-v2 from origin/main. Only pre-existing status entry was the untracked BRD. No conflicting tracked edits or divergent fetched teammate branch. Local feature/premium-ui-redesign points to earlier merge 261ea3c. T G S Sri Ram's initial application 003f9f4 and merge underpin Vasanthkeerthan's redesign. Coordinate edits to backend routers, schema and tests with the initial implementation owner and App, pages, components, styles and browser fixtures with the redesign owner. Unpublished work is unknown. No staging, commit, push or merge.

## Business understanding

Sections 1–2 pp1–2 and §6 pp12–14 call for one historical record across simultaneous training cohorts. Replace paper tracking with daily capture, transparent online requests and decisions, automatic percentages and daily, monthly, individual and batch reporting. The intended sequence is setup and assignment → dated submission → pending application → authorized decision and notification → attendance sync and recalculation → role-specific reports.

- Admin (§3 pp2–6) signs in, changes password, manages generated batch IDs, names, courses, date ranges, trainers, rosters and active/completed/inactive state. Maintain trainer IDs, names, login/contact details and multiple assignments, plus learner identifiers, contacts, course, joining date, status and transfers. Admin can manually mark and correct, inspect academy, batch or learner by date/month/year, filter leave by batch, learner and date, review with remarks and export reports. Eight metrics cover learners, trainers, active batches, today's present, absent and approved leave, pending applications and academy rate. Current counts use active profiles and fold Late into present.
- Trainer (§4 pp6–9) sees assigned batches, details, learner contacts and roster without batch creation/deletion. Dashboard covers assigned batches, learners, today's summary including present, absent and approved leave, pending requests and batch percentages. Select batch and date, mark each learner, submit once and correct within policy. Review reason, dates, attachments and history, decide with remarks when enabled and export scoped reports.
- Learner (§5 pp9–12) sees own name, ID, batch, course, working days, present, absent, approved leave, percentage, pending count and recent history. Apply with full/half day, from/to dates, reason and optional evidence. Record submission time automatically. Show dates, reason, submission, status and remarks. Only pending requests can be cancelled. No self-approval or editing final outcomes. Calendar examples use green present, red absent, yellow late, blue approved leave and grey holidays/non-working days.
- The batch examples illustrate numbered cohorts across different paths. The five-person marking example yields two present, one absent, one late and one on approved leave. §5.6 explicitly counts Late despite shorthand in the formula. For 22 working days with 16 present, two late, two absent and two approved leave, 18 attended divided by 20 countable gives 90%. Pending remains pending. Exclude holidays and non-working days.

## Evidence and limitations

|Baseline check|Observed result|
|---|---|
|backend virtualenv python -m pytest -q|5 passed in 8.16 s on temporary SQLite. One Starlette TestClient/httpx deprecation warning. Includes exact BRD arithmetic.|
|frontend tsc --noEmit and Vite build to isolated node_modules/.audit-v2-dist|No TS diagnostics. Vite succeeded. Entry 294.25 kB, gzip 92.10 kB. 37 JS files total 1,006,069 bytes. ApexCharts 575.33 kB triggers size warning. CSS 784.64 kB. Previous 1,188.91 and 294.50 kB historical figures were not reproduced from earlier commits.|
|frontend npm.cmd test|Passed locally against isolated synthetic SQLite. Three roles, chart/theme/palette, guards, upload, decision, lock, correction, five report modes and both formats for staff, imports, policy toggle, cancellation, recovery and retry. Recovery success demonstrates the unsafe demo flow.|
|verify.py --scan with temporary browser script copy redirecting output only|32 JSON results, zero axe violations under configured WCAG tags. No existing captures overwritten. Does not establish WCAG AA or full viewport coverage.|
|Repository scope|Tracked backend, frontend and docs including router registration, models, guards, schemas, services, client, routes, page interactions, CSS/assets, verification scripts, SQL and existing guides. Static review plus existing regression checks. No production data, live MySQL, race tests, manual screen reader review or formal security test.|

React 19, TypeScript, Vite, Tabler, ApexCharts, lazy routes, shared CaliboLogo, theme and dashboard components are present. FastAPI registers six router modules, uses SQLAlchemy, bcrypt, JWT expiry, active-user checks and role dependencies. §13 p19 suggests React/HTML/CSS/JS with Bootstrap or Material UI, Spring Boot or Flask/FastAPI, MySQL or PostgreSQL, JWT/RBAC, VS Code or IntelliJ, Postman, Git/GitHub and MySQL Workbench. Mentor finalizes choices. Preserve existing stack. §9 pp15–16 lists 12 suggested tables, all represented in ORM and schema.sql plus system_settings. User profiles link to assignments, attendance, leave and audit records. No tracked versioned migration chain found. create_all cannot demonstrate upgrades.

## Findings in priority order

1. **Release blocker — identity and scope.** auth.py forgot_password returns the reset token to the requester and stores it directly. ForgotPasswordPage and workflows depend on this. admin.py learner_batch_history checks role but omits assigned-batch filtering. reports.py individual_learner_report authorizes the current batch then fetches attendance and leave by learner across batches. Export reuses this path. Treat as source findings. No live data accessed.
2. **Release blocker — write consistency.** attendance.py mark validates active status and assignment dates. import_attendance_sheet omits those checks, trainer correction period and non-working-day checks. A trainer without a profile gets an unrestricted import scope sentinel. Mark, correction and import accept On Leave without proof of approval. Approval in leaves.py overwrites existing attendance without AttendanceAuditLog. Same-status remarks edits also lack history. Import commits accepted rows alongside errors. Composite attendance uniqueness cannot resolve conflicting updates.
3. **Historical accuracy.** admin.py transfer uses the same date for old end and new start while roster predicates include both. Future transfers change active flags immediately. No database guarantee of one active link. Approval uses the request batch across the entire interval. Overlap checks protect sequential approvals but no visible serialization prevents simultaneous decisions. Duplicate pending requests can be saved. Decision, notification and attendance generally share a commit. common.ensure_default_settings can commit during reads when defaults are missing.
4. **Calculation.** common.compute_attendance_summary takes the larger of scheduled days and raw status counts. It cannot validate dates or approval provenance. Monthly and calendar readers can include future leave in records against elapsed working days. A learner joining halfway through a 20-day month and attending all ten eligible days could show 50% instead of 100%. Dashboard uses current headcount over a rolling window starting today minus 30 inclusive. Weekly groups by learner across batches. Calendar gives saved rows priority over pending. Sunday plus explicit holidays, zero percent for no days, whole-day sync for half-day and no separate pending adjustment are existing behaviors requiring review.
5. **Reports and operations.** Admin attendance UI sends date and month/year filters but relies on local search for individual learners. Admin leave UI sends status and batch despite API date and learner support. History stops at 500 and logs at 200. Individual export contains date, status and remarks only. Staff downloads require content parity checks. Dashboard loops over batches and list serializers query related rows. Validate query plans before adding indexes.
6. **Hardening.** Review config defaults, seed and import credentials, reset storage, localStorage bearer exposure, CORS allowlist, rate limits, validation and error logging. Leave files use generated names but size is checked after reading, with user extension retained. Spreadsheet imports read entire files. Bound uploads, validate content and protect spreadsheet cells. No app-level throttling evident. These are review findings, not a penetration-test result.

## Expected interfaces (§11 pp16–18)

31 requested screen functions map to 22 named page routes excluding redirects and fallback, with 21 lazy page components. Shared views and dialogs account for the difference. Presence alone does not verify compliance.

|Role|Screen function → route or embedded surface|
|---|---|
|Common p17|Login → /login, forgot password → /forgot-password, change password → /change-password, user profile → /profile|
|Admin p17|Dashboard → /admin, batch management → /admin/batches, trainer management and assignment → /admin/trainers, learner management and assignment → /admin/learners, attendance management → /admin/attendance, leave management → /admin/leaves, daily, monthly and individual reports → /admin/reports, holiday management → /admin/settings|
|Trainer p17|Dashboard → /trainer, assigned batches and batch learner list → /trainer/batches, mark → /trainer/mark-attendance, history → /trainer/history, requests and approval/rejection → /trainer/leaves, batch reports → /trainer/reports|
|Learner p18|Dashboard → /learner, my attendance and monthly calendar → /learner/calendar, apply → /learner/apply-leave, applications and details → /learner/leaves, my profile → /profile|

## Submission inventory (§14 pp19–20)

|ID|Deliverable|Evidence and outstanding work|
|---|---|---|
|01|Business understanding|brd-understanding.md and this audit. Distinguish meeting additions from official scope.|
|02|Use case diagram|diagrams.md §1. Review authority paths.|
|03|Data flow diagram|diagrams.md §2–3. Reconcile uploads and decision flow.|
|04|ER diagram|diagrams.md §4. Check constraints against migrated schema.|
|05|Database schema|schema.sql and entities.py. Verify MySQL parity.|
|06|Wireframes or screen designs|redesign.md, branding.md and running pages. Curate sanitized captures.|
|07|Frontend|frontend/src builds. Resolve identified filter gaps.|
|08|REST APIs|backend/app and /docs. Validate contracts.|
|09|Database integration|database.py and seed.py. MySQL verification outstanding.|
|10|Authentication and RBAC|auth.py, deps.py and App.tsx. Blocked by recovery and scope.|
|11|Attendance|attendance.py. Resolve integrity and audit gaps.|
|12|Leave|leaves.py. Resolve transitions and partial days.|
|13|Daily and monthly reports|reports.py and ReportsPage. Reconcile totals.|
|14|API documentation|api-spec.md advertises PATCH and single GET operations absent from admin.py. Regenerate from OpenAPI.|
|15|GitHub source|Remote verified at baseline. Audit remains local.|
|16|Project documentation|README, phase3-report.md and docs inventory. Update after remediation.|
|17|Final demonstration|Regression workflows provide rehearsal inputs. Live three-role demonstration outstanding.|

§16 p21 sequences planning, UI/database design, authentication, admin, trainer, learner, leave, reports, integration/testing and presentation. §17 pp21–22 evaluates business logic, relationships, permissions, calculation accuracy, leave workflow, usability, API design, validation/error handling, code quality and presentation. Demonstrate all three roles with realistic synthetic data across batches and explain the workflow and results.
