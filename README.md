# Calibo AI Academy — Attendance & Leave Tracking System

A full-stack, role-based **Attendance & Leave Tracking System** built for **Calibo AI Academy** using **Python FastAPI**, **MySQL 8.0**, **React + TypeScript**, and the **[Tabler](https://github.com/tabler/tabler) (`@tabler/core`)** responsive dashboard UI kit.

---

## Key Capabilities by Role

### Admin Portal
- **Executive Dashboard**: 8 live KPI cards (Total Learners, Total Trainers, Active Batches, Academy Attendance %, Present/Absent/On Leave Today, Pending Leave Requests), Batch-wise Attendance Bar Chart, and Daily Trend Area Chart.
- **Batch Management**: Create, update, activate/deactivate/complete batches with auto-generated IDs (`BAT-001`, e.g. *DIET Path-1 Batch-1*, *AI Academy Batch-1*), trainer links, and learner roster inspection.
- **Trainer Management**: Add, edit, activate/deactivate trainers (`TRN-001`) and assign them to one or multiple batches.
- **Learner Management**: Register, edit, activate/deactivate learners (`LRN-001`), **transfer learners across batches while preserving all historical attendance**, and **bulk import** learners via `.xlsx` / `.csv`.
- **Attendance Management & Import**: Filter academy-wide records by batch, date, month, or status; manually mark or correct records (every change logged in `attendance_audit_logs`); and **import existing attendance sheets** (`.xlsx` / `.csv`).
- **Leave Management**: View All/Pending/Approved/Rejected/Cancelled requests, inspect supporting attachments, and approve/reject with remarks.
- **Holidays & Policy Settings**: Configure academy holidays/non-working days and toggle business policies (trainer leave approval authority, trainer correction window days, past-date leave rules, multi-trainer batch support).

### Trainer Portal
- **Trainer Dashboard**: Scoped KPIs and batch attendance % chart strictly for Admin-assigned batches.
- **My Assigned Batches**: View assigned batch details and learner contact rosters (read-only for batch creation/deletion).
- **Daily Attendance Marking**: Interactive roster with one-click `Present` / `Late` / `Absent` controls, "Mark All Present" helper, and automatic locking (`On Leave`) for approved leaves.
- **Attendance History & Corrections**: Edit submitted records within the Admin-configured correction window with mandatory audit reasons.
- **Leave Review**: Review and approve/reject leave applications for learners in assigned batches (when enabled by Admin policy).
- **Batch Reports**: Daily, Weekly, Monthly, and Individual learner reports scoped to assigned batches with `.xlsx` and `.csv` export.

### Learner Portal
- **Learner Dashboard**: Personal batch/course details, working days, present/late/absent/leave counts, current attendance percentage, and breakdown chart.
- **Monthly Attendance Calendar**: Interactive color-coded calendar following exact academy indicators:
  - **Green** — Present
  - **Red** — Absent
  - **Yellow** — Late
  - **Blue** — Approved Leave
  - **Grey** — Holiday / Non-working Day (Sundays & configured academy holidays)
- **Apply for Leave**: Submit `Full Day` or `Half Day` requests with optional document upload (up to 5 MB) and automatic overlap validation against approved leaves.
- **Track & Manage Leaves**: Monitor real-time status (`Pending`, `Approved`, `Rejected`, `Cancelled`), read Trainer/Admin remarks, and cancel pending requests.
- **In-App Notifications**: Bell notifications with unread badge for leave submissions, approvals, and rejections.

---

## Attendance Percentage Formula

Calculated automatically whenever attendance or leave status changes:

$$\text{Attendance \%} = \frac{\text{Present Days} + \text{Late Days}}{\text{Total Working Days} - \text{Approved Leave Days}} \times 100$$

- **Present** & **Late**: Counted as attended.
- **Absent**: Counted as not attended.
- **Approved Leave**: Excluded from countable working days and automatically synced to `attendance` as `On Leave`.
- **Pending Leave**: Remains pending until reviewed; not treated as approved leave.
- **Holidays & Sundays**: Excluded from countable working days.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite 6, React Router 7, `@tabler/core` (Bootstrap 5), `@tabler/icons-react`, ApexCharts |
| **Backend** | Python 3.14, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT (`python-jose`), `bcrypt`, `openpyxl` |
| **Database** | MySQL 8.0 (`pymysql` driver) — 13 normalized tables |
| **Testing** | `pytest` + FastAPI `TestClient` (`httpx`) |

---

## Repository Structure

```text
calibo_attendance/
├── backend/
│   ├── app/
│   │   ├── models/          # 13 SQLAlchemy ORM entities
│   │   ├── routers/         # auth, admin, attendance, leaves, reports, notifications
│   │   ├── services/        # Attendance formula, working-day helpers, settings, notifications
│   │   ├── config.py        # Environment settings loader
│   │   ├── database.py      # SQLAlchemy engine & session dependency
│   │   ├── deps.py          # JWT auth & RBAC dependencies
│   │   ├── main.py          # FastAPI entrypoint & CORS
│   │   ├── schemas.py       # Pydantic request/response schemas
│   │   ├── security.py      # bcrypt hashing & JWT helpers
│   │   └── seed.py          # Auto DB creation & realistic Calibo AI Academy seed data
│   ├── tests/               # Automated pytest integration & business-rule tests
│   ├── .env.example         # Environment configuration template
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/             # Authenticated fetch & file download client
│   │   ├── components/      # Tabler Layout shell, ApexChart, StatusBadge
│   │   ├── context/         # AuthContext + Light/Dark theme persistence
│   │   ├── pages/           # common/, admin/, trainer/, learner/, shared/
│   │   ├── styles/          # Custom calendar & modal styles over Tabler
│   │   └── types/           # TypeScript interfaces
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts       # /api proxy to FastAPI (127.0.0.1:8000)
├── docs/
│   ├── api-spec.md          # REST API reference
│   ├── brd-understanding.md # Reconciled BRD & stakeholder meeting notes
│   ├── diagrams.md          # Mermaid Use Case, DFD (Level 0 & 1), ER Diagram
│   └── schema.sql           # Standalone MySQL 8.0 DDL script (13 tables)
├── .gitignore
└── README.md
```

---

## Local Setup & Run Instructions

### Prerequisites
- **Python 3.11+** (tested on Python 3.14)
- **Node.js 20+** and **npm**
- **MySQL Server 8.0+**

### 1. Clone & Configure Environment
```powershell
git clone https://github.com/tgssriram8719/calibo_attendance.git
cd calibo_attendance
```

Create `backend\.env` from the template:
```powershell
copy backend\.env.example backend\.env
```
Edit `backend\.env` and set your MySQL credentials in `DATABASE_URL`:
```ini
DATABASE_URL=mysql+pymysql://root:YOUR_PASSWORD@localhost:3306/calibo_attendance
```
> **Note:** If your MySQL password contains special URL characters (such as `@`, `#`, `:`, or `/`), URL-encode them (for example, encode `@` as `%40`).

*(Optional)* You can also inspect or run the raw DDL directly in MySQL Workbench via [docs/schema.sql](docs/schema.sql).

### 2. Setup & Start Backend (FastAPI)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Creates the MySQL database/tables if missing and seeds realistic sample data
python -m app.seed

# Start FastAPI server on port 8000
uvicorn app.main:app --reload --port 8000
```
- Interactive Swagger API Docs: `http://127.0.0.1:8000/docs`

### 3. Setup & Start Frontend (React + Tabler)
Open a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser.

---

## Seeded Demo Accounts

The login page includes **Demo Quick-Fill** buttons, or you can sign in manually:

| Role | Email / Username | Password | Scope |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@calibo.ai` / `admin` | `Admin@123` | Full academy access |
| **Trainer** | `karthik.trainer@calibo.ai` | `Trainer@123` | Assigned batches (`DIET Path-1 Batch-1`, `AI Academy Batch-1`) |
| **Learner** | `ananya.learner@calibo.ai` | `Learner@123` | Personal dashboard, calendar & leave portal |

Additional seeded trainers (`meera.trainer@calibo.ai`, `arjun.trainer@calibo.ai`) and 20 learners across 4 batches are ready for testing.

---

## Testing & Production Build

### Backend Tests (`pytest`)
```powershell
cd backend
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe -m pytest tests -v
```
Covers the BRD §5.6 attendance percentage formula, RBAC isolation, leave approval auto-sync, overlap & overwrite protection, correction audit logs, batch transfers, and Excel/CSV import & export.

### Frontend Production Build
```powershell
cd frontend
npm run build
```

---

## Documentation
- [BRD Understanding](docs/brd-understanding.md)
- [Use Case, DFD & ER Diagrams](docs/diagrams.md)
- [MySQL 8.0 Schema](docs/schema.sql)
- [REST API Reference](docs/api-spec.md)
