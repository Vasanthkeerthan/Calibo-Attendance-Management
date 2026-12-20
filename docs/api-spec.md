# REST API Reference — Calibo AI Academy

## Academy Intelligence 2.0 additions

All routes below require a bearer token. Dates use YYYY-MM-DD. Assignment and self-access checks run on the server.

| Routes under /api | Scope and behavior |
| --- | --- |
| GET attendance/history and attendance/audit-logs | Use paginated=true with limit (up to 500) and offset. The envelope contains items, total, limit, offset and has_more. The default array response retains X-Total-Count and X-Has-More. Existing role restrictions apply. |
| GET intelligence/risk-review, intelligence/batch-comparison and intelligence/punctuality | Admin and assigned Trainer. Advisory explanations, pooled comparisons and counts of recorded Late outcomes. |
| GET intelligence/heatmap and intelligence/learner-360/{learner_id} | Authorized staff and the learner concerned. Learner responses exclude staff advisory details. |
| GET intelligence/commitment | Learner only. Personal streak, summary and encouragement. |
| GET operations/submission-tracker | Staff, optional target_date. Completion counts eligible learners covered by a mark or approved full-day leave once each. |
| GET operations/activity-centre | Admin only. Search corrections and decisions with search, event_type, limit and offset. |
| GET operations/search?q=... | Scoped matches for staff. Learners receive empty directory results. |
| POST learners/import-preview and attendance/import-preview | Multipart file, CSV or XLSX. Learners import is Admin only. Attendance accepts Admin or assigned Trainer. Check can_import, valid_count, error_count and errors. Submit the file to the corresponding import route for fresh validation and atomic writes. |
| GET notifications and POST notifications/sync-alerts | Filter by category and unread_only before the latest 40 results. Staff sync creates personal reminders for today. Existing read routes remain scoped. |
| GET assistant/suggestions and POST assistant/ask | Send a JSON object with a question of 1 to 400 characters. Receive answer, source, data_period, links and disclaimer. No external inference, writes or free-form database commands. |

## Attendance responses in Increment 3

- GET /api/admin/dashboard and /api/trainer/dashboard accept optional batch_id and paired month and year. The default attendance range is today and the previous 30 dates. Summary and batch_stats use that period. Today, headcounts and pending inbox metrics retain their current meanings.
- GET /api/learner/dashboard returns overall summary since joining. GET /api/attendance/my-calendar defaults to the academy month. Calendar statuses include Unmarked, Pending Leave, Half Day, Review, Ineligible, Holiday and Future.
- Under /api/reports, daily requires batch_id and report_date. Weekly uses start_date and optional batch_id. Monthly requires month, year and batch_id. Batch-summary accepts optional month/year and batch_id. Individual uses learner_id (optional for self), optional batch_id and optional month/year, defaulting to overall. Trainer individual history is restricted to a current assignment. Monthly bounds require month 1 through 12 and year 1000 through 9999. Invalid pairs return 422.
- Read [summary fields](ATTENDANCE_CALCULATION_ENGINE.md) before consuming nullable attendance_percentage or countable_working_days. Batch average_attendance_percentage is a compatibility name for the pooled value. Daily totals expose missing and pending separately. A report summary describes the full authorized selection before text search.
- Staff exports use report_type daily, weekly, monthly, batch or individual with the same filters and format csv or xlsx. Optional search filters non-individual rows. Each row includes counts, percentage in points, Calculation, From, To and As of. Unavailable values are blank. Individual rows repeat the period totals alongside each history date. Empty lists yield headers only. Requests rerun the query, so intervening writes can change the download.

Interactive OpenAPI / Swagger documentation is available outside production at `/docs` and `/redoc`.

## Authentication (`/api/auth`)
- `POST /api/auth/login` — Authenticate with username or email + password; returns JWT access token and user profile.
- `GET /api/auth/me` — Get current authenticated user profile (plus trainer/learner details).
- `POST /api/auth/change-password` — Invalidate previous sessions, clear pending recovery and return a replacement access_token.
- `POST /api/auth/forgot-password` — Return generic administrator guidance. Public token issuance is disabled.
- `POST /api/auth/reset-password` — Disabled (403) outside isolated test delivery.

## Admin Management (`/api/admin`)
- `GET /api/admin/dashboard` — Academy KPIs, today's summary, batch comparison, and recorded dates in the ten-calendar-day window ending today.
- `GET/POST /api/batches`, `GET/PUT/PATCH /api/batches/{id}` — Batch CRUD & status toggle.
- `GET/POST /api/trainers`, `GET/PUT/PATCH /api/trainers/{id}`, `POST /api/trainers/{id}/assign-batches` — Trainer CRUD & batch assignment.
- `GET/POST /api/learners`, `GET/PUT/PATCH /api/learners/{id}`, `POST /api/learners/{id}/transfer-batch` — Learner CRUD & batch transfer preserving historical attendance.
- `POST /api/learners/import` & `GET /api/learners/import-template` — Bulk learner import via `.xlsx`/`.csv`.
- `GET/POST/DELETE /api/holidays` — Holiday & non-working day management.
- `GET/PUT /api/settings` — Admin policy toggles (`trainer_can_approve_leave`, `trainer_correction_window_days`, `allow_past_date_leave`, `allow_multiple_trainers_per_batch`).

## Attendance (`/api/attendance`)
- `GET /api/attendance/sheet?batch_id=&attendance_date=` — Fetch roster + pre-filled statuses (including auto `On Leave` locks) for marking.
- `POST /api/attendance/mark` — Submit daily attendance records for a batch and date.
- `PUT /api/attendance/{id}` — Correct an attendance record (validates correction window, protects approved leaves, writes `attendance_audit_logs`).
- `GET /api/attendance/history` — Filterable records by batch, learner, date, month/year, status.
- `GET /api/attendance/audit-logs` — Audit trail of all corrections.
- `POST /api/attendance/import` & `GET /api/attendance/import-template` — Import attendance sheet from `.xlsx`/`.csv`.
- `GET /api/attendance/my-calendar?month=&year=` — Learner's color-coded monthly calendar and breakdown.

## Leaves (`/api/leaves`)
- `POST /api/leaves` — Learner submits leave application (multipart form with optional document upload).
- `GET /api/leaves` — List leave applications (role-scoped + filters: status, batch, learner, date).
- `GET /api/leaves/{id}` — Detailed leave application + approval history.
- `POST /api/leaves/{id}/decision` — Approve or reject leave with remarks; sends a notification and synchronizes approved full working days only. Half days remain unresolved.
- `POST /api/leaves/{id}/cancel` — Learner cancels own pending leave.

## Reports & Exports (`/api/reports`)
- `GET /api/reports/daily` — Daily batch attendance report.
- `GET /api/reports/weekly` — Weekly batch attendance breakdown & trend.
- `GET /api/reports/monthly` — Monthly learner-wise summary with automatic attendance percentage.
- `GET /api/reports/individual` — Individual learner attendance & leave history.
- `GET /api/reports/batch-summary` — Cross-batch summary report.
- `GET /api/reports/export?report_type=&format=xlsx|csv` — Download formatted Excel or CSV report.

## Notifications (`/api/notifications`)
- `GET /api/notifications` — List current user's notifications and unread count.
- `POST /api/notifications/{id}/read` & `POST /api/notifications/read-all` — Mark read.
