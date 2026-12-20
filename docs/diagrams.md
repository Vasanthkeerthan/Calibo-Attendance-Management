# System Architecture Diagrams

## 1. Use Case Diagram

```mermaid
flowchart LR
    Admin([Admin])
    Trainer([Trainer])
    Learner([Learner])

    subgraph Calibo["Calibo AI Academy — Attendance & Leave System"]
        UC1["Login / Profile / Change Password"]
        UC2["Manage Batches, Trainers, Learners"]
        UC3["Assign Trainers & Transfer Learners"]
        UC4["Manage Holidays & Policy Settings"]
        UC5["Mark & Correct Daily Attendance"]
        UC6["Import Attendance / Learners (Excel/CSV)"]
        UC7["Apply for Leave & Cancel Pending"]
        UC8["Approve / Reject Leave Requests"]
        UC9["View Calendar & Notifications"]
        UC10["Generate & Export Reports (Daily/Weekly/Monthly)"]
    end

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC8
    Admin --> UC10

    Trainer --> UC1
    Trainer --> UC5
    Trainer --> UC8
    Trainer --> UC9
    Trainer --> UC10

    Learner --> UC1
    Learner --> UC7
    Learner --> UC9
```

## 2. Data Flow Diagram (DFD Level 0 — Context)

```mermaid
flowchart TB
    Admin[Admin] -->|Batch/User Setup, Policies, Corrections| SYS((Attendance & Leave System))
    SYS -->|Academy KPIs, Reports, Audit Logs| Admin

    Trainer[Trainer] -->|Daily Attendance, Leave Decisions| SYS
    SYS -->|Assigned Rosters, Pending Leaves, Batch Reports| Trainer

    Learner[Learner] -->|Leave Applications, Cancellations| SYS
    SYS -->|Attendance %, Calendar, Leave Status, Alerts| Learner
```

## 3. Data Flow Diagram (DFD Level 1 — Core Processes)

```mermaid
flowchart LR
    U[Authenticated User] -->|Credentials| P1[1.0 Auth & RBAC]
    P1 --> DB1[(users / trainers / learners)]

    A[Admin] -->|Setup & Transfers| P2[2.0 Batch & Roster Mgmt]
    P2 --> DB2[(batches / assignments)]

    T[Trainer / Admin] -->|Daily Marks / Import| P3[3.0 Attendance Engine]
    P3 --> DB3[(attendance / audit_logs)]

    L[Learner] -->|Leave Request| P4[4.0 Leave Workflow]
    T -->|Approve / Reject| P4
    P4 -->|Auto-Sync On Leave| P3
    P4 --> DB4[(leave_applications / approvals)]
    P4 -->|Alerts| DB5[(notifications)]

    DB3 --> P5[5.0 Analytics & Export]
    DB4 --> P5
    P5 -->|Daily / Weekly / Monthly / XLSX / CSV| U
```

## 4. Entity Relationship Diagram (ER Diagram)

```mermaid
erDiagram
    users ||--o| trainers : "profile"
    users ||--o| learners : "profile"
    batches ||--o{ trainer_batches : "assigned"
    trainers ||--o{ trainer_batches : "teaches"
    batches ||--o{ learner_batches : "enrolls"
    learners ||--o{ learner_batches : "history"
    learners ||--o{ attendance : "records"
    batches ||--o{ attendance : "batch_records"
    users ||--o{ attendance : "marked_by"
    leave_applications o|--o{ attendance : "synchronizes"
    users ||--o{ attendance_audit_logs : "changed_by"
    attendance ||--o{ attendance_audit_logs : "audit_trail"
    learners ||--o{ leave_applications : "requests"
    batches ||--o{ leave_applications : "batch_leaves"
    leave_applications ||--o{ leave_approvals : "decisions"
    users ||--o{ leave_approvals : "acted_by"
    users ||--o{ notifications : "receives"
```

See [database design](DATABASE_DESIGN.md) for standalone holiday and settings tables, constraints and transaction boundaries.
