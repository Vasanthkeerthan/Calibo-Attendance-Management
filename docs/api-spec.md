# REST API Reference — Calibo AI Academy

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
- `POST /api/leaves/{id}/decision` — Approve or reject leave with remarks; auto-updates `attendance` to `On Leave` on approval and sends notification.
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
