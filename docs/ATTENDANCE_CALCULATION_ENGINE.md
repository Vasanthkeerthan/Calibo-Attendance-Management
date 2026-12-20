# Attendance calculation engine

## Entry point

Use backend/app/services/calculation.py Period with the session, authenticated actor, inclusive start and end and optional authorized learner and batch IDs. The internal today argument permits deterministic tests. Production callers use academy_today. Reports validate access before returning identifiers. A learner must match the requested profile. Trainer records are limited by current active assignments and assignment start dates. Individual trainer reports additionally require the current learner assignment. The compatibility helper in common.py accepts already resolved records only and delegates arithmetic to summarize. No application reader uses that helper for raw attendance.

## Evaluation

1. Intersect requested range with joining date, batch start/end, learner assignment start/end, authorized trainer start and elapsed business date. Ignore unassigned gaps. Preserve closed assignments regardless of current status.
2. Fetch the scoped batches, holiday dates, memberships, attendance and intersecting pending/approved applications. Only detail views read attendance remarks. No SQL runs inside the learner-day loop.
3. Group by learner and date. A second visible owner produces one review day with no allocation to either batch. Imported overlapping assignments must be remediated before migration. A single-batch query cannot detect out-of-scope conflicts.
4. Exclude configured closures first. Recognize approved full days from leave dates even if a cached mark is missing. Half days require review. Pending days stay separate. Otherwise use the mark or Unmarked. An unsubstantiated On Leave label cannot establish an exclusion.
5. Accumulate once by date, learner/batch pair, batch and entire selection. Pool raw counts before rounding percentages to two decimals. A learner returning to a previous batch has one row per batch. Do not sum batch headcounts to infer unique learners.
6. Recompute on read. Dashboards, calendar, reports and downloads share the same evaluator. Audit and raw attendance history remain event views. Concurrent requests can see different commits.

## Response contract

|Fields|Meaning|
|---|---|
|period.start, end, as_of, elapsed_through|ISO dates. Elapsed end is null when no requested date has elapsed.|
|eligible_working_days, total_working_days|Equivalent fields after calendar exclusions, before full-day leave. Aggregate units are learner-days.|
|non_working_days, approved_leave_days, excluded_days|Closures in the eligible interval, approved working dates, and their disjoint sum.|
|present_days, late_days, absent_days, attended_days|Confirmed outcomes and combined present plus late.|
|missing_days, pending_days, half_days, review_days, unresolved_days|Separate unresolved outcomes and their sum.|
|countable_working_days|Eligible minus approved full-day leave. Null when weighting or ownership is blocked.|
|attendance_percentage, calculation_status|Number for complete or provisional. Null for unavailable. A resolved zero numerator with a positive denominator yields 0%.|

[Business rules](BUSINESS_RULES.md) give the formula. [Policy decisions](ATTENDANCE_POLICY_CLARIFICATIONS.md) define open cases. For example, ten attended days out of ten plus zero out of twenty yields 10/30 or 33.33% pooled. An unweighted mean would give 50%.

## Limits

Memory scales with scoped marks and expanded leave dates. CPU scales with eligible learner-days. Individual history includes unrecorded working dates and preserves previously recorded holiday rows for traceability. An empty selection returns an empty list. Detailed exports and UI search operate in memory. Current headcounts and pending inbox counts are independent of historical attendance. The calendar has no historical version table. See [verification](TEST_REPORT.md).
