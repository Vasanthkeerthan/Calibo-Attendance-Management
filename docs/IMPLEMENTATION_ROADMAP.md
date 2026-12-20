# Implementation sequence for approval

## Increment 3 approval gate

The [shared engine](ATTENDANCE_CALCULATION_ENGINE.md) and report parity checks address the original calculation work. Further work is paused for review. Recommended Increment 4 after approval would apply signed calendar and leave decisions, validate authorized historical access after transfers and extend multi-batch performance and export tests. Keep unresolved results explicit until approval. Dashboard redesign and intelligence work remain outside this increment.

## Increment 2 disposition

Order 2 and the database integrity portions of order 3 are complete in the isolated lab. See [Increment 2 results](INCREMENT_2_REPORT.md). Next approval should cover remaining attendance and leave write rules and eligible-day semantics. Confirm half days, pending and missing marks, zero denominators, transfer ownership, historical staff visibility and academy timezone before resolving policy-dependent calculations. Keep risk thresholds and intelligence work deferred.

## Earlier record

## Increment 1 disposition

Order 1 is implemented locally. See [verification and limitations](INCREMENT_1_REPORT.md). The original sequence and estimates below document the approval baseline. Next approval is for order 2 only, isolated MySQL verification and database reliability planning. No schema change has been made. The recovery decision is now a trusted channel for future enablement. Public self-service stays disabled.

## Original audit baseline

Only discovery and audit are complete. No application change is authorized by this plan. See [findings](GAP_ANALYSIS.md) and [matrix](BRD_COMPLIANCE_MATRIX.md). Work on the feature branch in reviewable increments. Fetch and check for overlapping work before each increment. Keep internal documents, credentials and local fixtures out of commits.

## Decisions requiring mentor clarification

|Decision|Observed behavior|Question to resolve|
|---|---|---|
|Half day|Accepted but approval creates whole On Leave rows|Which fraction is excluded, how is the other half marked, and are multi-day half requests permitted?|
|Pending and rejected|Calendar can show pending, saved marks take precedence and scheduled denominator remains|How should pending days affect provisional rates, existing marks and post-rejection backfill?|
|Missing and empty|Unmarked scheduled days lower rates and empty periods show zero|Should incomplete submissions suppress a final rate, and should zero eligible days show N/A?|
|Schedule|Sunday and explicit holidays excluded, trainer window defaults to three calendar days|Which recurring days, timezone, cutoff, future marking and correction rules apply?|
|Transfers|Both intervals include transfer date|Which batch owns that day, how should future transfers and leave spanning a move work, and what history may former trainers see? Keep access within assigned scope.|
|Aggregates|Rolling window, active headcount and pooled rates|Confirm reporting period, active versus total headcount, Late in daily present totals, weighted versus mean rates and rounding.|
|Recovery and risk|No approved target identified|Who sets the target, warning levels and trend window? Label any demo settings and prohibit automatic penalties.|
|Account recovery|Demo token returned directly|Which trusted private recovery channel is available? Keep self-service reset unavailable until secure delivery exists.|

## Mandatory work first

Estimates are relative implementation and test effort. Small means a localized change, medium spans a workflow, large involves multiple readers/writers or database transitions. P0 blocks real-data use. P1 blocks submission readiness. Start regression tests alongside every fix.

|Order and priority|Scope and dependency|Exit evidence|Size|
|---|---|---|---|
|1 P0 • D security containment|First isolate reset and enforce learner/batch scope in history, reports, exports and imports. Update recovery UI and tests together. Review defaults, secrets, token lifetime/revocation, rate limits, CORS and upload limits.|Generic responses without tokens, trusted single-use recovery or disabled flow, unrelated/transfer/missing-profile denial tests, own records still accessible. FR-01/02/17/20.|Large|
|2 P0 • C/D database baseline|Provision disposable MySQL with synthetic fixtures. Compare SQL and ORM. Decide interval semantics. Inventory duplicates before introducing versioned migrations, rollback and restore rehearsal. No destructive DDL without approval.|Clean install and upgrade parity, one active assignment under concurrent transfer, correct day boundaries. BR-01–07/16.|Large|
|3 P0 • C attendance and leave writes|After 2, share eligibility, authority, correction window and leave linkage across mark, import, correction and approval. Lock transitions per learner, recheck overlap, keep decision, notification, attendance and audit atomic. Move settings initialization outside writes.|Race two submissions, decisions and cancellation. Inject failure before commit. Assert rollback, dated eligibility, actor/time and old/new values, past-date settings, approved protection and pending behavior. FR-08–13/19.|Large|
|4 P0 • C calculation|After policy decisions and dated membership, build one backend service intersecting requested dates, as-of date, joining, assignments, batch dates and working schedule. Apply approved fractions and explicit pending policy. Remove raw-count fallback.|Retain 22→20→90% test. Cover zero days, all leave, all absent/present, late, pending, rejected, half, holiday, off-day, join, transfer, corrections, month/year rollover and future leave. Assert identical results in all readers. FR-03/16.|Large|
|5 P1 • E reports and remaining role workflows|After 1–4, reconcile daily, monthly, individual, batch, trainer and personal reports, weekly extension, dashboards and calendars. Finish date/learner filtering and pagination. Validate file contents and limit queries.|Compare authorized rows, metadata, totals and missing entries against independent fixtures. Parse XLSX and CSV. Test invalid dates, empty results, both authorities, account lifecycle, assignments, settings, notifications and all dashboard metrics.|Large|
|6 P1 • J/K mandatory gate|Review all matrix rows with executable evidence on MySQL and browser workflows. Measure entry, total JS, route/dashboard rendering, API latency, query count and report duration on documented fixtures.|Resolve critical gaps and obtain acceptance of mandatory scope before F. Record failures and remaining limitations. Repeat after each enhancement.|Large|

## Enhancements after the mandatory gate

|Sequence|Feasibility and dependency|Size|
|---|---|---|
|F1 risk and F2 recovery|Feasible using approved thresholds and service outputs. Show reasons for trend, streak and missing records separately. For decimal target t below 1 use max(0, ceil((t × countable − attended)/(1 − t))). Handle no data, 100%, already met and insufficient schedule. State no further absences assumed. Show feasibility only with reliable dates.|Medium each|
|F3 heatmaps and F5 comparisons|Extend calendar with accessible weekly/monthly cells, keyboard detail, holiday, missing and pending distinctions. Aggregate authorized dated rosters for absence, leave, consistency and submission completeness. No public learner rankings.|Large|
|F4 profile and F6 notifications|Combine scoped identity, membership, history, trends, recovery and authorized corrections. Extend inbox with event identity, deduplication, links and read state. Require reliable events and access checks on navigation.|Large|
|G workflow improvements|Reuse existing templates, imports, leave details and review dialogs. Add bounded preview, per-row validation, confirmation, atomic learner import and audit. Extend filters, branded print/PDF and Admin-only immutable activity views. Depends on audited writes and scoped reports.|Large|
|H dashboards|Keep all metrics and primary actions, existing logo, fonts, tokens, themes and lazy routes. Add academy comparisons, filters and presentation, trainer tasks and progress, learner goals, timeline and calendar. Reuse F data and verify chart alternatives.|Large|
|I optional|Presentation and non-sensitive widget preferences are feasible locally (small). Installability needs HTTPS and static-only caching (medium). Protected health needs operational metrics (medium). Deterministic authorized analytics needs bounded queries and access tests (large). Defer external services.|Mixed|
|J–L final validation and submission|Repeat performance checks and role scenarios. Test light/dark at 1920×1080, 1440×900, 1280×800, 1024×768, 768×1024, 390×844 and 360×800. Check keyboard, focus return, contrast, labels, touch, motion, charts and screen readers. Refresh diagrams, sanitized before/after captures, API, architecture, database, rules, security, test and user guides, checklist and demo script against all 17 deliverables.|Large|

**Original approval request (superseded)** — begin order 1 only, then present its test evidence and remaining risks before continuing. Policy decisions can proceed independently. No public deployment, external messaging, push or merge is included.
