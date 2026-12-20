# Calibo AI Academy — Attendance & Leave Management

## Academy Intelligence 2.0

Read the [local review and verification report](docs/ACADEMY_INTELLIGENCE_REVIEW.md) for setup, role walkthroughs, evidence and open decisions. The feature branch adds advisory attendance insights, submission tracking, import previews and a deterministic assistant. It uses the existing schema and dependencies.

## Attendance calculations

Install the updated backend requirements including tzdata. The API uses ACADEMY_TIMEZONE=Asia/Kolkata and NON_WORKING_WEEKDAYS=[6] as temporary defaults alongside the holiday table. Numeric pooled rates are provisional. Missing and pending records are separate from absences. N/A indicates no countable days or an unresolved calculation. Review [business rules](docs/BUSINESS_RULES.md), [open decisions](docs/ATTENDANCE_POLICY_CLARIFICATIONS.md), [calculation contract](docs/ATTENDANCE_CALCULATION_ENGINE.md) and [Increment 3 verification](docs/TEST_REPORT.md).

Calibo AI Academy brings attendance, leave review and reporting into one workspace. Administrators manage academy records, trainers mark attendance for assigned batches, and learners track their own attendance and leave requests.

**Project status** — The frontend redesign and Calibo branding are implemented. The BRD audit and isolated MySQL reliability checks are documented in [Increment 2](docs/INCREMENT_2_REPORT.md). Full compliance is pending.

## What each role can do

| Role | Workflows |
| --- | --- |
| Admin | Monitor trends, manage batches and people, import records, review leave, correct attendance with an audit reason, configure holidays and export reports. |
| Trainer | Review assigned batches, mark daily attendance, inspect history, review leave when authorized and generate reports. |
| Learner | Check attendance totals and calendar entries, request leave with supporting documents, track decisions and cancel pending requests. |

Attendance counts present and late days as attended. Approved full-day leave is excluded from the working-day denominator. Pending requests do not reduce that denominator. Configured weekly closures and academy holidays are excluded.

## Redesign and attribution

The original application and repository history are credited to T G S Sri Ram and Tentu Gowri subrahmanya sri ram as recorded in [Git history](https://github.com/Vasanthkeerthan/Calibo-Attendance-Management/commits/main/).

[Vasanthkeerthan](https://github.com/Vasanthkeerthan) contributed the Phase 3 frontend redesign and integration of the supplied Calibo artwork. This work includes responsive bento dashboards, interactive charts, themed navigation, authentication screens, searchable tables, loading and error states, branded printable reports, browser and mobile icons, and automated browser checks. The redesign retains the existing API contracts, backend business logic and database schema.

## Technology

- React 19, TypeScript, Vite, React Router, Tabler, ApexCharts and locally bundled fonts
- FastAPI, Pydantic, SQLAlchemy, PyMySQL, MySQL, JWT authentication and openpyxl
- pytest, Playwright Core with Microsoft Edge, axe-core and temporary SQLite test databases

## Local setup

These commands use Windows PowerShell. Install Git, Python 3.12, Node.js 22 with npm and MySQL 8. Use an isolated local development database and synthetic data only.

```powershell
git clone --branch feature/academy-intelligence-v2 https://github.com/Vasanthkeerthan/Calibo-Attendance-Management.git
Set-Location Calibo-Attendance-Management
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the ignored `backend/.env` locally. Set `DATABASE_URL` to a SQLAlchemy MySQL URL using the PyMySQL driver, with a dedicated database and user. Explicitly set `APP_ENV=development` for local use. Set `JWT_SECRET_KEY` to a fresh private random key (for example 32 random bytes encoded as hex). Replace all placeholders. Existing sessions require a fresh login. Check `CORS_ORIGINS` for the frontend origin. Keep private values out of source control.

From `backend`, run the following after confirming the database target. Use a pre-created disposable development database. Apply [reviewed Alembic migrations](docs/DATABASE_MIGRATION_GUIDE.md) through 003 first. The optional seed command checks the MySQL revision and prompts for a new administrator password on an empty database. Other synthetic accounts have random inaccessible passwords. Create additional interactive accounts as administrator. Skip seeding for an existing database. Never seed production.

```powershell
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal from the repository root, start the frontend.

```powershell
Set-Location frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [the local app](http://127.0.0.1:5173/login). Use a local synthetic account provisioned by the development database owner. The Vite proxy sends `/api` requests to FastAPI on port 8000. Check [API health](http://127.0.0.1:8000/api/health) if the app cannot connect.

## Verification

Run from the repository root after installing dependencies. The browser scripts expect Microsoft Edge and the Windows virtual environment above. They start temporary local servers, generate disposable account passwords and use isolated SQLite fixtures. No running MySQL instance is needed for these tests.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm run build
npm test
npm run branding
npm run scan
```

The production build goes to `frontend/dist`. Run `npm run capture` for additional screenshots. Local review outputs under `phase3-local` are ignored.

For a separate disposable MySQL 8 test server, run `backend\.venv\Scripts\python.exe backend\mysql_lab.py --browser` from the repository root. The lab requires an installed MySQL server binary and does not use a running academy database. See the [migration guide](docs/DATABASE_MIGRATION_GUIDE.md) and [test evidence](docs/MYSQL_INTEGRATION_REPORT.md).

## Known limitations

- Public password reset is disabled pending trusted delivery. Use the isolated test suite for recovery lifecycle verification. Imported learner rows require an explicit password. Development credentials from previous installations must be rotated separately. See [security review](docs/SECURITY_REVIEW.md) and [Increment 1 results](docs/INCREMENT_1_REPORT.md).
- Browser tests cover selected workflows in Edge. Automated accessibility checks do not establish full WCAG conformance. Cross-browser, assistive technology and production MySQL validation remain separate checks.
- The deferred ApexCharts bundle exceeds Vite's default chunk warning threshold. The temporary preview gateway and its access files are local tooling excluded from this repository.

## Documentation

See the [workflow checklist](docs/redesign.md), [verification report](docs/phase3-report.md), [branding guide](docs/branding.md), [API reference](docs/api-spec.md), [requirements notes](docs/brd-understanding.md) and [diagrams](docs/diagrams.md).
