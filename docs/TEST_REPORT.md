# Academy Intelligence 2.0 verification

[Final verification and limitations](ACADEMY_INTELLIGENCE_REVIEW.md) supersede the historical baseline below. The final runs passed 43 SQLite cases, 29 isolated MySQL cases and all three browser roles on both databases.

# Increment 3 verification

All inputs were synthetic. The pre-change checkpoint passed the original 15 SQLite and 27 isolated MySQL tests. The final runs below include those tests. Counts are pytest cases, with multiple assertions and file reads inside each. Do not add repeated runs.

|Final run|Passed|Failed|Skipped|Duration|
|---|---:|---:|---:|---:|
|SQLite regression and calculation|36|0|0|29.38 s|
|Isolated MySQL 8.0.46|29|0|0|13.94 s|
|Backend total|65|0|0|Excludes browser time|

## What was exercised

- tests/test_calculation.py covers the 22-day example, all present, late or absent, joining at beginning, middle, end and in future, empty periods, holiday before joining, alternate weekday closures, holiday during leave, full and half days, all leave, pending, cancelled, rejected, missing, orphan leave, future approvals and marks, closed inactive assignments, return to a prior batch, assignment gaps, leave crossing assignments, year rollover, February 29 and the IST midnight boundary.
- calculation_checks.py runs on both databases. A fixed February 2021 fixture yields 10/10 and 0/20. Admin and trainer summaries reconcile to 33.33%. Personal calendar and individual monthly totals match. Learner overall matches the overall report. Ten CSV/XLSX combinations per database are parsed with csv and openpyxl, checking counts, rates, statuses, dates and selected identifiers. Additional reads verify filtering and unavailable half-day cells. One admin correction changes pooled attendance to 30% and personal attendance to 90%. Replay produces one audit row. Expired trainer correction, out-of-scope reads and pre-join, closed and protected imports are denied.
- mysql_cases.py retains migration, uniqueness, competing submissions, corrections, decision conflicts, transfer collisions and rollback checks. New coverage verifies approved insert audit, half-day blocking and repeat decisions. Test fixtures for successful imports now select a working date on the development schedule.
- Edge workflows against disposable MySQL passed for Admin, Trainer and Learner. Checks include gauges and KPI values, theme, command palette, role guards, approval, marking, correction, imports, five staff report modes, downloads, cancellation and error retry. Content reconciliation is automated at the HTTP layer.
- TypeScript no-emit check and Vite production build passed. Initial JS 294.31 kB, gzip 92.13 kB, compared with 294.26 and 92.11 kB at baseline. All JS chunks total 1,006,818 bytes. Deferred ApexCharts remains above 500 kB.
- Local SQLite browser scan passed with zero axe violations across 32 views. Capture passed with 37 images in temporary storage. Responsive checks covered 1920x1080, 1440x900, 1280x800, 1024x768, 768x1024, 390x844 and 360x800. Both dashboard themes were exercised. Automated checks cannot establish complete accessibility or cross-browser compatibility.

An intermediate label edit broke TypeScript and blocked a browser run. The corrected build and subsequent runs passed. Both backend suites emit a Starlette TestClient/httpx deprecation warning.

## Performance observations

Single local TestClient requests including authentication, serialization and test harness overhead. The baseline used the same synthetic lab before the checkpoint. Query counts include access checks.

|Route|Baseline queries|Final queries|Baseline ms|Final ms|
|---|---:|---:|---:|---:|
|Admin dashboard|10|11|27.54|41.09|
|Trainer dashboard|14|14|30.66|42.86|
|Learner dashboard|7|10|18.83|31.45|
|Monthly|5|7|17.86|27.28|
|Batch summary|9|8|19.19|26.12|
|Individual|12|15|21.84|31.79|

The first implementation used 17, 11 and 21 queries for trainer dashboard, batch summary and individual. Reusing scoped trainer dates and removing duplicate checks brought these to 14, 8 and 15. Eligibility and approval reads still add cost. All six observed route times increased. These are single samples without latency percentiles.

|Learners|Stored marks over 60 dates|Engine SQL statements|Engine and row construction ms|
|---:|---:|---:|---:|
|10|600|5|89.82|
|100|6,000|5|117.22|
|1,000|60,000|5|789.84|

The single-batch admin probe includes connection setup and can include first-use overhead. It asserts constant query count and 100% for eligible present days. This is synthetic evidence only. Large in-memory exports, sustained parallel load and multiple batches need separate measurement.

## Reproduction

From backend use the project interpreter to run python -m pytest -q and python mysql_lab.py --browser. Use the isolated lab only. From frontend run the TypeScript and production build, npm run scan and npm run capture as described in the README. This run redirected build and capture output to local scratch locations to preserve prior artifacts.
