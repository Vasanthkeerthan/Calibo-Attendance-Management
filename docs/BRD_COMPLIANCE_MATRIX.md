# Academy BRD compliance matrix

## Academy Intelligence 2.0 update

See [verification evidence](ACADEMY_INTELLIGENCE_REVIEW.md). FR-06 and FR-09 now include validated import previews. Learner imports commit atomically. FR-10 gains Admin activity search. FR-13 and BR-14 have updated evidence below. FR-19 includes category filters and scoped daily reminders. FR-20 retains both spreadsheet formats with additional browser print support. No policy-dependent rating has been promoted on the strength of a demonstration.

## Increment 3 update

I3 covers services/calculation.py, tests/test_calculation.py, calculation_checks.py and mysql_cases.py. See [test report](TEST_REPORT.md) and [open decisions](ATTENDANCE_POLICY_CLARIFICATIONS.md). FR-03, FR-15, FR-16 and FR-18 move from incorrectly implemented to partially implemented. Historical notes below refer to earlier checkpoints.

Audit of b11a68c on 20 December 2026. See [source, screen and deliverable inventory](GAP_ANALYSIS.md) and [approval roadmap](IMPLEMENTATION_ROADMAP.md). Page references follow the local DOCX saved layout. FR priorities are official. Other priorities are audit recommendations. IDs outside §7 follow document order.

## Increment 2 update

I2 denotes [MySQL lab evidence](MYSQL_INTEGRATION_REPORT.md), backend/mysql_cases.py, services/transactions.py and Alembic 001?003. See [database design](DATABASE_DESIGN.md). Only the isolated test environment has been verified. BR-06 is verified as a narrow database invariant. Parent functions retain their separate broader assessments.

## Increment 1 update

See [security evidence](SECURITY_REVIEW.md). I1 denotes the isolated security suite in backend/tests/test_security.py and backend/app/services/access.py supports current object scope. Status changes cover tested paths only. Historical boundaries remain provisional.

## Reading the evidence

- Under backend/app, auth, attendance, reports, admin, notifications and leaves mean routers/{name}.py. common means services/common.py. UI names after / expand to frontend/src/pages/{role}/{name}Page.tsx, with Reports under shared, authentication under common, Layout in components and App in src. All routes start with /api/. Sibling actions inherit the preceding resource prefix. See also schemas.py, security.py, models/entities.py and docs/schema.sql.
- Database keys are U users, P learners, T trainers, B batches, LB learner_batches, TB trainer_batches, A attendance, G attendance_audit_logs, L leave_applications, V leave_approvals, N notifications, H holidays and S system_settings.
- Evidence codes refer to backend/tests/test_attendance_system.py. F covers 22 days and 90%, R checks trainer batch isolation and learner restrictions, L covers pending, approval, overlap, lock and unread count, T covers mark, correction log and transfer, E covers attendance spreadsheet import and monthly XLSX / weekly CSV response types. W denotes related steps in frontend/workflows.mjs. S in evidence means static inspection only. Codes establish limited coverage of a path, never every assertion in a row.
- Implemented but not verified means evidence is incomplete even when a happy path passed. Partially implemented means some necessary behavior is missing or unresolved. Incorrectly implemented means code contradicts a requirement in at least one scenario. No whole FR received Fully implemented and verified.

## Mandatory functions

|ID|Section and page|Requirement|Priority|Existing implementation|Source|API|DB|Evidence|Compliance status|Gap|Recommended solution|
|---|---|---|---|---|---|---|---|---|---|---|---|
|FR-01|§7 p14 + §3.1,4.1,5.1 p2/6/9|Login|High|Email or username, bcrypt, expiring JWT, password change|auth / Login|auth/login,me,change-password|U|R L T W I1|Implemented but not verified|Recovery disabled pending trusted delivery|Review operational reset channel and legacy credentials|
|FR-02|§7 p14 + §4.1,5.1 p6/9|Role authorization|High|Bearer dependency, role guards and filtered lists|deps.py admin reports / App.tsx|learners/{id}/batch-history, reports/individual|U LB TB A L|R W I1|Partially implemented|Batch and owner checks added, historical policy provisional|Confirm date boundaries and test MySQL|
|FR-03|§7 p14 + §3.2 p2|Admin dashboard|High|Eight KPIs and batch trends|calculation admin / AdminDashboard|admin/dashboard|B P T A L H|W I3|Partially implemented|Dated dashboard reconciles, aggregate provisional|Confirm weighting and business calendar|
|FR-04|§7 p14 + §3.3 p2–3|Batch management|High|Generated code, course, dates, lifecycle, roster|admin / Batches|batches, batches/{id}, batches/{id}/learners|B LB TB|W|Implemented but not verified|Update and lifecycle coverage incomplete|Test invalid dates, state and roster transitions|
|FR-05|§7 p14 + §3.4 p3–4|Trainer management|High|Create, list, edit contact and status, link accounts|admin / Trainers|trainers, trainers/{id}|U T TB|S|Implemented but not verified|Deactivation and duplicate cases untested|Test account/profile consistency|
|FR-06|§7 p14 + §3.5 p4|Learner management|High|Register, edit, status, import and transfer|admin / Learners|learners, learners/{id}, learners/import|U P LB|T W I2|Partially implemented|Transfer requires unambiguous current day|Confirm historical policy and account lifecycle|
|FR-07|§7 p14 + §3.3–4 p2–4|Trainer assignment|High|Admin replaces batch links under multiple-trainer policy|admin / Trainers|trainers/{id}/assign-batches, settings|TB T B S|R|Implemented but not verified|Seeded links only in R|Test reassignment and policy off|
|FR-08|§7 p14 + §3.5 p4|Learner assignment|High|Join date and transfer intervals|admin / Learners|learners, learners/{id}/transfer-batch|LB P B|T I2|Partially implemented|Unique active slot and serialized transfer, temporary date rule|Confirm boundary and migration of historical overlaps|
|FR-09|§7 p14 + §4.4 p7–8|Daily marking|High|Dated roster, active check, submit, history, import|attendance / MarkAttendance AdminAttendance|attendance/sheet,mark,import,history|A LB P H L|R T E W I1 I2 I3|Partially implemented|Elapsed date and roster guards added, historical activation uncertain|Confirm inactive record policy|
|FR-10|§7 p14 + §3.6,4.4 p4–5/8|Corrections|Medium|Window, leave lock, reason and audit|attendance leaves / TrainerHistory AdminAttendance|attendance/{id},mark,import,audit-logs|A G S L|T L W I2|Partially implemented|Serialized correction audit and import window guard added|Test expiry edge cases and authorized leave correction policy|
|FR-11|§7 p14 + §5.3–4 p10–11|Leave application|High|Full/half, reason, attachment, pending, past-date setting|leaves / ApplyLeave|leaves, leaves/{id}/attachment|L LB S|L W I2|Partially implemented|Exact pending retries and invalid intervals blocked, overlapping pending policy open|Verify half days, varying payloads and attachment lifecycle|
|FR-12|§7 p14 + §3.7,4.5 p5/8–9|Leave decisions|High|Pending check, authority toggle, remarks, approval row and sync|leaves / AdminLeaves TrainerLeaves|leaves/{id}/decision, settings|L V A N TB S|L W I2 I3|Partially implemented|Full-day sync audited, half days held unresolved|Approve partial credit and legacy handling|
|FR-13|§7 p14 + §3.7,5.4 p5/10–11|Leave history|High|Scoped list/detail, remarks and pending cancellation|leaves / LearnerLeaves AdminLeaves TrainerLeaves|leaves, leaves/{id}, leaves/{id}/cancel|L V TB|W|Partially implemented|Admin date and exact learner filters connected, completed decisions have a timeline|Verify edge cases across transfers|
|FR-14|§7 p14 + §3.8,4.6 p5/9|Daily reports|High|Dated batch roster, statuses, unmarked and totals|calculation reports / Reports|reports/daily|A B LB P|W I2 I3|Partially implemented|Daily roster and export checked, unresolved outcomes remain|Approve pending and missing rules|
|FR-15|§7 p14 + §3.8,4.6 p5/9|Monthly reports|High|Per learner counts, countable days and percentage|calculation reports common / Reports|reports/monthly|A LB B H|W E I3|Partially implemented|Mid-month join and exports reconcile, incomplete periods provisional|Confirm incomplete-day treatment|
|FR-16|§7 p14 + §5.6 p12|Attendance percentage|High|Shared summary counts present plus late and removes leave|calculation common admin attendance reports / LearnerCalendar|attendance/my-calendar, reports/monthly, learner/dashboard|A H LB L B|F I3|Partially implemented|One engine verifies 90% and 100% examples, partial days unavailable|Obtain policy decisions|
|FR-17|§7 p14 + §3.8,4.6 p6/9|Individual report|High|Personal or selected profile, monthly history and leave list|calculation reports / Reports|reports/individual|P LB TB L A|W I1 I3|Partially implemented|Dated labels and self totals checked, historical trainer scope restricted|Confirm post-transfer access|
|FR-18|§7 p14 + §3.8 p6|Batch report|High|Batch totals and aggregate percentage|calculation reports / Reports|reports/batch-summary|B LB A H|W I3|Partially implemented|Dated learner-days pooled and tested, weighting provisional|Confirm group weighting|
|FR-19|§7 p14 + §4.5,5.3 p8–10|Notifications|Medium|Submission and decision inbox with read actions|leaves notifications / Layout.tsx|notifications, notifications/{id}/read, notifications/read-all|N U TB L|L|Implemented but not verified|Scoped filtering and alert sync exercised, full read-state matrix outstanding|Test both outcomes and cross-user denial|
|FR-20|§7 p14 + §3.8,4.6 p6/9|Excel and CSV export|Medium|Report handlers feed openpyxl and CSV|calculation reports / Reports|reports/export|A LB TB P L B|E W I1 I3|Partially implemented|All five modes parsed in both formats, selected fixtures only|Expand hostile cell and large workbook coverage|

## Linked requirements and acceptance tests

Every FR reference below joins to the implementation, files, endpoints, database keys and related test evidence above. Evidence applies only to the steps described in the legend. Extra cross-cutting evidence includes the build for NFR-02, the browser scan for NFR-03 and the schema for BR-01 through BR-06. UC-04 spans pp18–19.

|ID|Section and page|Requirement|Priority|Implementation and evidence via FR|Compliance status|Gap or remaining check|Recommended solution|
|---|---|---|---|---|---|---|---|
|NFR-01|§8 p15|Security|High|FR-01, FR-02|Partially implemented|Reset disabled and sessions bound, operational hardening outstanding|Review delivery, session storage and shared rate limiting|
|NFR-02|§8 p15|Performance|Medium|FR-03, FR-15|Partially implemented|Five engine reads for 10 to 1000 learners, more reads on some routes|Measure sustained multi-batch traffic|
|NFR-03|§8 p15|Usability|Medium|FR-03, FR-09, FR-13|Implemented but not verified|Responsive flows exercised only in selected states|Manual keyboard, mobile and assistive checks|
|NFR-04|§8 p15|Scalability|Medium|FR-06, FR-15, FR-18|Partially implemented|Lists materialized before filtering or paging|SQL scope, pagination and synthetic load tests|
|NFR-05|§8 p15|Data integrity|High|FR-08, FR-09, FR-11, FR-12|Partially implemented|Unique attendance and active slot tested, interval protection depends on application writers|Verify operational controls and retention|
|NFR-06|§8 p15|Maintainability|Medium|FR-16, FR-20|Partially implemented|Calculation centralized, some writer guards still repeated|Monitor reader and writer parity|
|NFR-07|§8 p15|Validation|High|FR-04, FR-11, FR-15|Partially implemented|Report months checked, file validation coverage incomplete|Extend malformed upload coverage|
|NFR-08|§8 p15|Auditability|High|FR-10, FR-12|Partially implemented|Sync audit added, prior remarks not stored separately|Review audit retention and remarks requirements|
|BR-01|§10 p16|Unique login per user|High|FR-01, FR-05, FR-06|Implemented but not verified|Unique username and email separately, ambiguous cross-field identifiers untested|Test uniqueness and identifier resolution|
|BR-02|§10 p16|One active batch per learner|High|FR-08|Partially implemented|At most one active assignment enforced, closed intervals validated in application|Confirm temporary transfer boundaries|
|BR-03|§10 p16|Multiple learners per batch|High|FR-04, FR-06|Implemented but not verified|Many links supported, no explicit cardinality assertion|Assert full roster with multiple members|
|BR-04|§10 p16|Multiple batches per trainer|High|FR-07|Implemented but not verified|Link pairs supported, replacement not proven|Test two simultaneous links|
|BR-05|§10 p16|Multiple trainers if Admin permits|High|FR-07|Implemented but not verified|Setting read, conflicting assignments untested|Verify both settings concurrently|
|BR-06|§10 p16|Unique learner/batch/day|High|FR-09|Fully implemented and verified|Unique key rejected duplicates and simultaneous submissions left one row|Retain negative insert and real concurrency tests|
|BR-07|§10 p16|Active and assigned on attendance date|High|FR-09|Partially implemented|Joining and batch dates enforced, historical status has no effective dates|Confirm historical inactivity|
|BR-08|§10 p16|Only authenticated learner submits leave|High|FR-11|Implemented but not verified|Learner guard present, negative coverage absent|Test anonymous, inactive and staff|
|BR-09|§10 p16|Only authorized leave decisions|High|FR-12|Implemented but not verified|UI toggle and server check, direct denials unproven|Test disabled and unrelated trainer requests|
|BR-10|§10 p16|Approval updates attendance|High|FR-12|Partially implemented|Full-day inserts and updates audited, half days blocked from full credit|Approve partial-day treatment|
|BR-11|§10 p16|Pending never automatically approved|High|FR-11, FR-16|Partially implemented|Pending tracked distinctly, denominator temporary|Confirm precedence when a mark exists|
|BR-12|§10 p16|Learner cannot edit attendance|High|FR-09, FR-10|Implemented but not verified|Mark, correction and import denial tested|Verify revocation during requests|
|BR-13|§10 p16|Trainer limited to assigned batches|High|FR-02, FR-17|Requires mentor clarification|Active assignment and date bounds enforced|Confirm historical-access policy|
|BR-14|§10 p16|Admin sees all batches and attendance|High|FR-04, FR-09|Partially implemented|History and audit provide paginated totals, browser checks page two|Confirm historical policy and large live datasets|
|BR-15|§10 p16|Recalculate after attendance or leave changes|High|FR-16, FR-12|Partially implemented|Dashboard and reports recalculate on read, unresolved policies remain|Confirm final denominator and correction policy|
|BR-16|§10 p16|Retain history after transfer|High|FR-08, FR-17|Partially implemented|Disjoint links and historical record preservation tested|Confirm effective day and trainer visibility|
|BR-17|§10 p16|Prevent duplicates and overlapping approvals|High|FR-09, FR-12|Partially implemented|Same-learner races serialized, direct database interval writes outside API remain possible|Restrict writes and test wider contention|
|BR-18|§10 p16|Log every attendance correction|High|FR-10, FR-12|Partially implemented|Auto-sync and remarks logging added, remarks details incomplete|Verify every correction path and retention|
|UC-01|§12 p18|Assigned trainer saves selected day for entire roster|High|FR-09|Partially implemented|Subset submissions accepted|Define completion and assert all eligible rows|
|UC-02|§12 p18|Active logged-in learner creates pending request|High|FR-11|Implemented but not verified|Happy path covered, inactive learner untested|Add negative fixture|
|UC-03|§12 p18|Authorized trainer or admin approves pending and syncs|High|FR-12|Partially implemented|Single terminal decision and rollback tested|Verify half-day and schedule semantics|
|UC-04|§12 p18–19|Monthly access by academy, assigned batch or self|High|FR-15, FR-17, FR-18, FR-16|Partially implemented|Assigned and personal scopes reconciled on synthetic data|Confirm former trainer scope|
|UC-05|§12 p19|Admin monthly report with all statuses, countable days and rate|High|FR-15|Partially implemented|Mid-month roster verified, unresolved statuses explicit|Approve policy for incomplete days|
|AC-01|§15 p20|Admin login and manage batches, trainers and learners|High|FR-01, FR-04, FR-05, FR-06|Partially implemented|Full edit and deactivation lifecycle untested|Exercise all entities end to end|
|AC-02|§15 p20|Admin assigns trainers and learners|High|FR-07, FR-08|Partially implemented|Transfer boundary and policy combinations|Test both assignment paths|
|AC-03|§15 p20|Trainer login and assigned-only access|High|FR-01, FR-02|Partially implemented|Login and assigned scope tested under provisional policy|Confirm assignment timing|
|AC-04|§15 p20|Trainer submits daily attendance|High|FR-09|Partially implemented|Roster completeness unproven|Read back entire sheet|
|AC-05|§15 p20|Learner login and own attendance|High|FR-01, FR-16|Implemented but not verified|Self-service flow observed, identity isolation unproven|Use two learners|
|AC-06|§15 p20|Learner applies for leave|High|FR-11|Implemented but not verified|Application works, invalid inputs incompletely tested|Check both types and date policy|
|AC-07|§15 p20|Trainer or admin approves or rejects|High|FR-12|Partially implemented|Approval, rejection and cancellation contention tested|Expand negative authority and boundary fixtures|
|AC-08|§15 p21|Approved leave reflected correctly|High|FR-12|Partially implemented|Half-day behavior unresolved|Verify working-day sync after policy decision|
|AC-09|§15 p21|Correct attendance percentage|High|FR-16|Partially implemented|Resolved examples pass, no official half-day rule|Approve blocked and provisional cases|
|AC-10|§15 p21|Admin daily and monthly reports|High|FR-14, FR-15|Partially implemented|Daily and monthly exports parsed, policy exceptions remain|Confirm incomplete periods|
|AC-11|§15 p21|Trainer assigned batch reports|High|FR-14, FR-15, FR-17, FR-18|Partially implemented|Trainer totals and scope tested, historical approval outstanding|Confirm cutoff|
|AC-12|§15 p21|Learner personal monthly attendance|High|FR-16|Partially implemented|Monthly calendar matches own report, policy cases remain|Confirm learner presentation|
|AC-13|§15 p21|Restricted information inaccessible|High|FR-01, FR-02, FR-17|Partially implemented|Reset and history exposure contained in tested cases|Review deployment configuration and remaining data paths|
|AC-14|§15 p21|No duplicate attendance or leave|High|FR-09, FR-11, FR-12|Partially implemented|Exact retry and competing writes covered, variant pending requests remain possible|Confirm duplicate definition and network retries|
