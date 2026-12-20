# Calibo Academy development handover for Antigravity

## Current local handover

The implementation now reaches 7d3d236 on feature/academy-intelligence-v2. See the [review report](ACADEMY_INTELLIGENCE_REVIEW.md) and [progress](ACADEMY_INTELLIGENCE_PROGRESS.md). Local commits remain unpublished. The earlier checkout instructions, results and roadmap below describe the pre-2.0 baseline. Keep runtime credentials and synthetic review folders private.

## Historical baseline

Open the repository root E:\Calibo-Attendance-Management in Antigravity. Use the integrated PowerShell terminal. The [GitHub repository](https://github.com/Vasanthkeerthan/Calibo-Attendance-Management) uses feature/academy-intelligence-v2 for this work. The last verified implementation checkpoint is d503dae2aa79e0799c6bf6e0c8bd133dd49ab1de. The next commit adds this handover. Use git rev-parse HEAD for the current branch tip. Git status statements in older reports describe those earlier reviews.

## Resume safely

For the existing checkout, inspect local work before updating. If the working tree has unexpected changes or the branch has diverged, preserve them and review before proceeding.

```powershell
Set-Location E:\Calibo-Attendance-Management
git status -sb
git fetch origin
git switch feature/academy-intelligence-v2
git pull --ff-only origin feature/academy-intelligence-v2
git rev-parse HEAD
git log -4 --oneline
```

For a new machine, clone from an empty parent directory using the branch-specific command in [README](../README.md). Do not clone over an existing checkout. Read [Increment 3](INCREMENT_3_REPORT.md), the [policy register](ATTENDANCE_POLICY_CLARIFICATIONS.md) and [BRD matrix](BRD_COMPLIANCE_MATRIX.md) before planning work. Increment 4 has not started. Wait for approval before implementing it.

## Architecture and checkpoints

- The b11a68c redesign supplies 22 screens, the CaliboLogo component and assets under frontend/public/branding, role navigation, interactive charts, light and dark themes and the command palette. React 19, TypeScript, Vite, React Router, Tabler and ApexCharts run in the browser. See frontend/src/pages, components and api.
- [Increment 1](INCREMENT_1_REPORT.md), 34f2dff, implemented authentication and role containment, scoped records, upload and import checks and security tests. FastAPI routes in backend/app/routers use Pydantic validation, JWT dependencies, bcrypt and shared services.
- [Increment 2](INCREMENT_2_REPORT.md), 49523f9, implemented SQLAlchemy and PyMySQL reliability safeguards, Alembic migrations 001 through 003, transaction locking and isolated MySQL integration tests. Models live under backend/app/models. See [database design](DATABASE_DESIGN.md).
- [Increment 3](ATTENDANCE_CALCULATION_ENGINE.md), d503dae, implemented the shared Period evaluator in backend/app/services/calculation.py. The three dashboards, personal calendar, five report modes, CSV and openpyxl exports share eligible dates and leave rules. Keep calculations server-side. See [API reference](api-spec.md) and [business rules](BUSINESS_RULES.md).

These increments are implemented within tested scope. The BRD still has 15 partial functional requirements and five with incomplete verification. FR-03, FR-15, FR-16 and FR-18 remain partial.

## Local setup and migrations

Use Windows PowerShell, Git, Python 3.12 or a compatible existing virtual environment, Node.js 22 with npm, MySQL 8 with InnoDB and Microsoft Edge for browser tests. Reuse installed dependencies if unchanged. For a fresh environment start in the repository root.

```powershell
Set-Location backend
if (!(Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Set-Location ..\frontend
npm.cmd ci
```

1. Provision a disposable local utf8mb4 schema on MySQL 8.0.16 or newer with strict mode and foreign keys enabled. Use synthetic data. Set up separate runtime DML and migration accounts following the [migration guide](DATABASE_MIGRATION_GUIDE.md).
2. Edit ignored backend/.env locally. Set APP_ENV=development, DATABASE_URL for the runtime MySQL PyMySQL account, a fresh random JWT_SECRET_KEY, local CORS_ORIGINS and private uploads directory. Keep secrets outside Git, screenshots, IDE prompts and command history. Never reuse demo credentials.
3. For a fresh schema supply MIGRATION_URL privately in the migration terminal environment. Alembic does not read the application .env. Confirm the target and grants first. From backend run the following in order, stopping on any error. For an existing database inspect current revision first and apply only outstanding revisions on a recoverable authorized copy. Never stamp over failed checks or execute baseline.sql separately.

```powershell
.\.venv\Scripts\python.exe -m alembic history
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade 001
.\.venv\Scripts\python.exe -m alembic upgrade 002
.\.venv\Scripts\python.exe -m alembic upgrade 003
.\.venv\Scripts\python.exe -m alembic current
```

Confirm 003 at head. Only on an empty development schema run `.\.venv\Scripts\python.exe -m app.seed` from backend and set a new administrator password at the prompt. Provision synthetic interactive users through Admin. MySQL DDL can commit independently. Only the 003 to 002 downgrade was rehearsed. Backup restoration and production cutover remain unverified.

## Start the application

In terminal one, without the migration credentials, start the API.

```powershell
Set-Location E:\Calibo-Attendance-Management\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In terminal two start Vite.

```powershell
Set-Location E:\Calibo-Attendance-Management\frontend
npm.cmd run dev -- --host 127.0.0.1
```

Check [API health](http://127.0.0.1:8000/api/health) and [local login](http://127.0.0.1:5173/login). Vite proxies /api to port 8000. Keep both services local. Stop each with Ctrl+C.

## Verification and limitations

The [test report](TEST_REPORT.md) records 36 SQLite and 29 MySQL 8.0.46 cases passed with zero failures or skips. All three MySQL browser workflows passed. The SQLite browser scan found zero axe violations across 32 views. Seven viewport sizes and both dashboard themes were exercised. The checkpoint rechecked TypeScript and the Vite production build, with initial JS 294.31 kB and gzip 92.13 kB. The deferred chart chunk exceeds 500 kB. TestClient emits a deprecation warning. Automated checks do not establish complete accessibility or production readiness.

From backend run `.\.venv\Scripts\python.exe -m pytest -q` and `.\.venv\Scripts\python.exe mysql_lab.py --browser` for database or authorization changes. The lab uses a disposable server and can locate mysqld through CALIBO_MYSQLD. From frontend run `npm.cmd run build`, `npm.cmd test`, `npm.cmd run scan` and `npm.cmd run capture` for relevant UI changes.

- Public password reset remains disabled pending a trusted delivery channel. Rotate legacy credentials outside Git. Review [security findings](SECURITY_REVIEW.md), audit retention, attachment handling and trainer access after transfer. The internal BRD and local access files stay outside Git.
- The synthetic 60,000-mark probe used five reads and 789.84 ms. All six measured routes took longer than the earlier baseline. Scope-aware reads, in-memory exports, the raw history limit and multi-batch concurrency warrant further measurement.
- Asia/Kolkata and NON_WORKING_WEEKDAYS=[6] are temporary settings. Browser pickers start from device time. Calendar changes lack effective-date versioning. Confirm time boundaries, calendar, historical inactivity and transfer ownership. Pending and unrecorded days are distinct from confirmed absences. Their denominator treatment and pooled rates are provisional. Half-day weighting remains unresolved. Zero countable days display N/A.
- Outstanding work includes mentor decisions, historical trainer visibility, broader export validation, audit detail, operational recovery and final acceptance testing. Review [gap analysis](GAP_ANALYSIS.md) before changing compliance statuses.

## Remaining roadmap, subject to approval

1. Attendance Intelligence 2.0
2. Advanced productivity features
3. Premium Dashboard 2.0
4. Intelligent Assistant
5. Final testing and submission

Promote regular attendance, punctuality, accountability and legitimate approved leave. Exclude absence allowance calculators, bunk planning, minimum attendance target calculators and future absence simulators. Never use provisional rates for sanctions. Keep the existing role boundaries and use the shared evaluator for any future analysis.
