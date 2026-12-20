# Database design ? Increment 2

The service uses SQLAlchemy 2 sessions, PyMySQL and MySQL InnoDB. Alembic owns MySQL schema evolution. SQLite create_all is for fast fixtures. The ORM lives in backend/app/models/entities.py. Revision 003 contains 13 application tables plus alembic_version. Roles are user enum values. Reset digest and UTC expiry are nullable user fields. No additional identity or recovery table is needed.

## Relationships

```mermaid
erDiagram
    users ||--o| learners : profile
    users ||--o| trainers : profile
    trainers ||--o{ trainer_batches : teaches
    batches ||--o{ trainer_batches : assigns
    learners ||--o{ learner_batches : enrollment
    batches ||--o{ learner_batches : roster
    learners ||--o{ leave_applications : requests
    batches ||--o{ leave_applications : scopes
    leave_applications ||--o{ leave_approvals : actions
    users ||--o{ leave_approvals : acts
    learners ||--o{ attendance : receives
    batches ||--o{ attendance : scopes
    users ||--o{ attendance : marks
    leave_applications o|--o{ attendance : synchronizes
    attendance ||--o{ attendance_audit_logs : changes
    users ||--o{ attendance_audit_logs : changes
    users ||--o{ notifications : receives
    holidays {
        date holiday_date UK
    }
    system_settings {
        string setting_key PK
    }
```

## Findings, safeguards and remaining gaps

|Tables|Verified structure and decisions|
|---|---|
|users, trainers, learners|Unique username, email, role-specific codes and profile user FKs. bcrypt hashes fit VARCHAR(255). SHA-256 digest fits VARCHAR(128). Separate unique email and username keys do not enforce cross-column identity uniqueness. Role-to-profile consistency and matching active flags remain application responsibilities. No live legacy data inspected.|
|batches, trainer_batches|Unique code and name, required course and dates, lifecycle enum. Added end ? start check. Unique trainer/batch pair. Active link and assigned_at guard visibility. Deleted links cannot supply full historical trainer entitlement. Retention and timezone need approval.|
|learner_batches|Required FKs and assigned date. Nullable end is open. Existing learner/active index retained. New date and boolean check plus generated nullable active_slot and unique (learner_id, active_slot) allow many inactive rows and at most one active. MySQL cannot check cross-row interval overlap with a simple CHECK. Preflight rejects old overlaps. API serializes changes. Restrict direct SQL writes.|
|attendance|Unique learner/batch/date, required learner, batch and marker FKs, DATE and four-state enum. New check rejects invalid low dates and empty enum. Strict SQL mode rejects invalid calendar dates and statuses. Batch/date and new date-only indexes serve distinct filters. Leave reference nullable for ordinary days. Membership, approval provenance and eligibility need transactional checks across tables. API schemas use status literals and a 500-character remarks bound.|
|leave_applications, leave_approvals|Required learner and batch, date bounds, status, leave type and reason. Evidence path optional. Index on learner/from/to. Added end ? start. Approval references request and actor. No unconditional unique reviewer or date restriction because requests cover ranges and the action table is historical. One terminal decision and overlap exclusion depend on serialized API writes.|
|attendance_audit_logs|Required attendance and actor, timestamp and new status. Nullable prior value and reason. Status changes from leave synchronization now generate logs. Remarks-only updates also log, but separate previous and updated remarks fields do not exist.|
|notifications|User FK, read flag, user/read index. Nullable reference_id is polymorphic, without an FK. Trainer visibility checks the referenced leave. New notification types require explicit authorization rules.|
|holidays, system_settings|Unique holiday date and string setting primary key. Policy reads now merge defaults without writes. Setup and settings updates flush under the caller's transaction. Policy typing remains in the application.|

**Parity.** The MySQL lab compares ORM-created and migrated tables by column name, compiled type, nullability, generated-column presence, primary key, FK source/destination and delete rule, index columns/uniqueness and check names. No mismatch in those checks. It does not prove equivalent arbitrary CHECK expressions, triggers, default expressions or data quality. The frozen legacy SQL supplies server defaults and ON UPDATE timestamps where the ORM uses Python defaults/onupdate. Fresh Alembic databases keep the legacy defaults. Adopting an ORM-built database does not backfill missing server defaults. Audit defaults before permitting non-ORM clients. Application timestamps are naive UTC, MySQL sessions use +00:00, and business dates still use the local server day.

**Retention.** Existing account/profile, batch, enrollment, leave, notification and attendance cascades can erase dependent history. Deleting a leave can clear attendance linkage, and deleting an actor can cascade leave actions. Marker and audit actor references restrict deletion. These inherited rules were preserved to avoid destructive changes. Prefer deactivation. Review retention and backup requirements before approving any FK replacement.

## Write protocols

The application uses READ COMMITTED for MySQL. Learner locks are acquired in ascending ID order with SELECT FOR UPDATE before dependent writes. A five-second InnoDB lock wait bounds individual waits. The learner row exists even when the attendance row does not. Each protected operation commits once. Failed requests roll back and close their session. There is no automatic replay.

- Mark validates scope and roster, locks learners, rechecks dated membership and approved leave, then inserts or updates. Duplicate inputs fail. Import validates all rows first, takes ordered locks and rechecks membership before saving. Corrections refresh the target under lock and log the committed sequence. Two valid edits can both succeed, with each change audited. Stale client edits are not versioned.
- Leave submission checks identical pending requests while holding the learner lock. Decision and cancellation locate a scoped request, lock the learner and re-read the request for update. Approval validates membership and non-overlap before updating the request, action, attendance, applicable audits and notification together. Attachment storage remains outside the SQL transaction. A failed application can leave an unreferenced file.
- Transfer locks the learner. Temporarily only today's explicit or default start in the target batch is accepted. The old inclusive interval closes the previous day and flushes before insertion. Block same-start, backdated, scheduled, conflicting historical intervals, existing attendance and pending or approved leave on or after the boundary. No existing attendance is reassigned. This containment convention requires mentor confirmation.
- Constraint and locking conflicts return generic 409 responses. Data errors return 422 and unavailable connections 503. Clients should reload before resubmission. A network interruption during commit can leave the outcome unknown. Pre-existing code generation by count and administrator batch-link updates still need contention review. No automatic retries or destructive repairs.

See [migration guide](DATABASE_MIGRATION_GUIDE.md) and [test evidence](MYSQL_INTEGRATION_REPORT.md).