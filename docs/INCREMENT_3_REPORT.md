# Increment 3 completion and approval gate

## Scope and checkpoint

Branch feature/academy-intelligence-v2. The pre-implementation fetch showed both remote tips at b11a68c with no incoming overlap. Local Increment 2 checkpoint 49523f94cf65cd6b4d7d2e291fc88bac7c756c98 follows 34f2dff. The internal BRD stayed untracked. No push, merge, production database change or Increment 4 implementation occurred. Increment 3 remains in the working tree.

## Findings and changes

Before this increment, whole-month denominators penalized late joins, active headcounts distorted historical results and raw marks and leave exclusions were evaluated differently by different readers. The [shared evaluator](ATTENDANCE_CALCULATION_ENGINE.md) now uses elapsed, dated learner-days and the configured calendar across all three dashboards, personal calendar, five report modes and both file formats. Full-day approvals are excluded once. Half days stay unresolved. Missing and pending days have distinct counts. Imports and corrections enforce working dates and leave protection. Full-day synchronization records an audit for both inserts and replacements.

|Example|Before|Verified result|
|---|---|---|
|BRD 22-day example|Standalone arithmetic passed|Dated engine returns 18/20 or 90%|
|Ten days attended since mid-month join|10/20 or 50%|10/10 or 100%|
|Two learners with different obligations|Current headcount could distort eligibility|10/30 or 33.33% provisional|
|Transfer and return|Current batch could replace historical roster|14 eligible days in original batch and five in second, one weekday gap excluded|
|Approved half day|Could create a full-day exclusion|No new full-day mark, rate unavailable|

## Compliance

|Requirement|Before|After|Remaining decision|
|---|---|---|---|
|FR-03 Admin dashboard|Incorrectly implemented|Partially implemented|Approve pooled rates and calendar|
|FR-15 Monthly report|Incorrectly implemented|Partially implemented|Confirm missing and pending treatment|
|FR-16 Attendance percentage|Incorrectly implemented|Partially implemented|Approve half-day weighting and zero-day handling|
|FR-18 Batch report|Incorrectly implemented|Partially implemented|Confirm weighting and ownership boundaries|

The [65-row matrix](BRD_COMPLIANCE_MATRIX.md) contains 15 partial functions and five with incomplete verification. No full functional compliance claim is made. [Test results and timings](TEST_REPORT.md) cover 36 SQLite and 29 MySQL tests, three role workflows, seven viewport sizes, 32 accessibility views and the production build.

## Change inventory

- Backend additions are app/services/calculation.py, calculation_checks.py and tests/test_calculation.py. Updates cover .env.example, requirements.txt, app/config.py, seed.py, services/access.py, common.py, transactions.py, routers/admin.py, attendance.py, leaves.py, reports.py, mysql_cases.py and the existing attendance and security fixtures.
- Frontend adds components/AttendanceRate.tsx and updates api/dashboard.ts, components/Overview.tsx, the three dashboard pages, LearnerCalendarPage, MarkAttendancePage, ReportsPage and workflows.mjs. Existing routes, logo, layouts and navigation remain in place.
- Documentation adds this report, [business rules](BUSINESS_RULES.md), engine contract, [policy register](ATTENDANCE_POLICY_CLARIFICATIONS.md) and test report. README, API reference, compliance matrix, gap analysis and roadmap were updated.

## Decision requested

Review the temporary settings and authorize any next increment separately. Recommended priorities are approved policy implementation, dated calendar changes, former-trainer access tests and larger multi-batch performance checks. Historical inactive status dates and legacy half-day reconciliation remain open. No automatic data repair was performed. The UI starts date pickers from device time while the server determines elapsed days in academy time. Avoid operational use of provisional results until policy approval.
