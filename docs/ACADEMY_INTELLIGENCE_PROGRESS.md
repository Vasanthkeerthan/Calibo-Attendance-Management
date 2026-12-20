# Calibo Academy Intelligence 2.0 — Development Progress

Branch: `feature/academy-intelligence-v2`
Verified handover checkpoint: `b6ff2fff697b9e12122403fe0677c566480e57e1`

## Phase Status Overview

| Phase | Name | Status | Checkpoint Commit | Notes |
| --- | --- | --- | --- | --- |
| Phase 0 | Mandatory BRD Verification & Performance Optimization | Completed | `a1f5cc1` | N+1 fixes, server-side pagination, FR-13 leave filters |
| Phase 1 | Attendance Intelligence 2.0 | Completed (pending commit) | TBD | Risk review, heatmaps, Learner 360°, commitment, punctuality, batch comparison |
| Phase 2 | Advanced Productivity Features | Pending | — | Notifications, submission tracker, bulk import preview, report builder + PDF, leave timeline, audit centre, command search |
| Phase 3 | Premium Dashboard 2.0 | Pending | — | Admin command centre, Trainer workspace, Learner commitment hub, Executive presentation mode, widget personalization |
| Phase 4 | Calibo Intelligent Assistant | Pending | — | Deterministic, permission-aware academy assistant |
| Phase 5 | Final Testing, Production Readiness & Submission | Pending | — | Full pytest + MySQL + browser + a11y + responsive + deliverables + docs |

## Phase 0 — Mandatory BRD Verification & Performance Optimization

- **Completed tasks:**
  - Verified Git branch `feature/academy-intelligence-v2`, clean tree at `b6ff2ff`, and read all handover docs + official local BRD (`Calibo_AI_Academy_Attendance&Leavetracking.docx`).
  - Eliminated N+1 queries in `list_batches` (12 → 4 queries), `list_trainers` (4 → 3), `list_learners` (182 → 3 queries; 107.37 ms → 14.68 ms on 60 learners!).
  - Optimized `admin_dashboard` (11 → 8 queries via combined KPI scalar subqueries & conditional pending count), `trainer_dashboard` (14 → 11 queries via preloaded `authorized_starts`), `learner_dashboard` (10 → 9 queries), and `reports/individual` (11 → 10 queries).
  - Cached `non_working_weekdays` lookup in `Period.__init__` outside learner-day loop.
  - Added server-side pagination (`limit`, `offset`, `search`, `from_date`, `to_date`, `paginated`, `X-Total-Count`, `X-Has-More`) to `GET /api/attendance/history` and `GET /api/attendance/audit-logs`, resolving the 500-record history cap (BR-14).
  - Updated `AdminAttendancePage.tsx` and `TrainerHistoryPage.tsx` to use server-side pagination with exact totals.
  - Added `from_date`, `to_date`, and `learner_id` filters to `AdminLeavesPage.tsx` (FR-13).
- **Files modified:**
  - `backend/app/services/calculation.py`
  - `backend/app/routers/admin.py`
  - `backend/app/routers/attendance.py`
  - `backend/app/routers/reports.py`
  - `frontend/src/pages/admin/AdminAttendancePage.tsx`
  - `frontend/src/pages/admin/AdminLeavesPage.tsx`
  - `frontend/src/pages/trainer/TrainerHistoryPage.tsx`
- **Tests executed:**
  - Baseline SQLite `pytest -q`: 36 passed, 0 failed (27.02s).
  - Phase 0 SQLite `pytest -q`: 36 passed, 0 failed (27.23s).
  - Benchmark (`bench_api.py`): verified query reductions and paginated access beyond 500 records (1,800 rows).
- **Policy blockers (unchanged, explicitly documented):**
  - Half-day weighting, pending leave denominator treatment, missing mark escalation, business calendar versioning, transfer-day ownership, historical trainer access post-transfer, pooled vs unweighted aggregate policy, and trusted password reset email delivery.
- **Next action:** Commit Phase 0 checkpoint and begin Phase 1 (Attendance Intelligence 2.0).


## Phase 1 — Attendance Intelligence 2.0

- **Completed tasks:**
  - Created `backend/app/services/intelligence.py` and `backend/app/routers/intelligence.py` powered by the centralized `Period` engine (`calculation.py`).
  - Implemented explainable advisory Risk Review (`GET /api/intelligence/risk-review`) with consecutive absence, total absence, repeated lateness, declining trend, and data completeness indicators; excludes approved leave and holidays.
  - Implemented Interactive Attendance Heatmap (`GET /api/intelligence/heatmap`) across Academy, Batch, and Learner scopes with consistent status palette (Emerald Present, Amber Late, Red Absent, Blue Approved Leave, Grey Holiday, Neutral Unmarked).
  - Implemented Learner 360° Profile (`GET /api/intelligence/learner-360/{learner_id}`) respecting historical assignment boundaries and hiding staff advisory labels from learners.
  - Implemented positive Attendance Commitment Hub (`GET /api/intelligence/commitment`) with attended-day streak (non-penalizing for approved leave/holidays), monthly consistency, and zero skip/bunk/absence-allowance calculators.
  - Implemented Punctuality Intelligence (`GET /api/intelligence/punctuality`) and Consistent-Period Batch Comparison (`GET /api/intelligence/batch-comparison`).
  - Built frontend `AttendanceHeatmap.tsx`, `IntelligencePage.tsx`, `Learner360Page.tsx`, and `CommitmentPage.tsx`, wired routes in `App.tsx`, and added nav links in `Layout.tsx`.
  - Added `.vscode/settings.json` (gitignored) pointing to `backend\.venv\Scripts\python.exe` to resolve IDE Python import diagnostics.
- **Tests executed:**
  - `pytest -q`: 38 passed, 0 failed (27.99s) including `tests/test_intelligence.py`.
  - `npm.cmd run build` (`tsc -b && vite build`): 0 errors, initial JS 296.83 kB (gzip 92.69 kB).
- **Next action:** Commit Phase 1 checkpoint and continue to Phase 2 (Advanced Productivity Features).
