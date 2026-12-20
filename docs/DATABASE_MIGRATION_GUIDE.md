# MySQL migration guide

Alembic was already a backend dependency. Use it as the single MySQL upgrade path. The old create_all helper could create missing tables but could not upgrade them. The original schema DDL without CREATE DATABASE or USE is frozen in backend/migrations/baseline.sql. Do not run it separately. docs/schema.sql is a read-only inspection aid. SQLite test creation stays independent.

## Rehearsal

From backend with the project virtual environment, run the disposable Windows lab. CALIBO_MYSQLD can specify an installed mysqld executable. The browser option requires local Edge and the frontend dependencies.

```powershell
.\.venv\Scripts\python.exe mysql_lab.py --browser
```

The lab starts a private server with no inherited MySQL configuration, a fresh temporary data directory and a loopback ephemeral port. It never accepts an existing database URL as its target. Initialization runs without a listener, then an initialization file assigns a random bootstrap secret on startup. Bootstrap provisions schema-scoped API and migration accounts. The API gets DML privileges only. The server shuts down and the lab's temporary directory is released afterwards. No persistent service, installation or existing database is required.

## Fresh or existing development schema

1. Use an explicitly selected disposable MySQL 8.0.16+ InnoDB schema, utf8mb4, strict mode and enforced FKs. Verify database identity, version, collation, timezone and grants. For an existing installation, work from a recoverable approved isolated copy. Quiesce writes and verify a backup before any upgrade. Never use production learner data for this procedure.
2. Supply MIGRATION_URL through a private process environment using a dedicated schema account with SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX and REFERENCES. Avoid shell history and command-line passwords. Keep the runtime DATABASE_URL separate. No URL is embedded in alembic.ini. The migration environment does not load the application .env.
3. From backend inspect history, then apply the reviewed revisions in order. Compare the schema with DATABASE_DESIGN.md after each step.

```powershell
.\.venv\Scripts\python.exe -m alembic history
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade 001
.\.venv\Scripts\python.exe -m alembic upgrade 002
.\.venv\Scripts\python.exe -m alembic upgrade 003
.\.venv\Scripts\python.exe -m alembic current
```

4. Revision 001 creates the frozen layout in an empty schema. An existing unversioned schema must have the expected tables, column types/nullability/auto-increment, primary and unique keys, required index columns, InnoDB and FK links/delete rules. Orphan checks must pass. Never stamp as a shortcut. Review defaults, collation, triggers and unexpected secondary indexes separately. Prior schema versions with other Alembic histories require manual review.
5. Revision 002 checks existing rows before additive DDL. It rejects reversed ranges, invalid attendance, multiple active assignments, interval collisions, overlapping approvals, duplicates, mismatched leave linkage and attendance outside membership. It adds four checks plus a virtual active slot and unique key. Revision 003 adds the attendance date index.
6. Confirm head 003, indexes, FK checks, record counts and clean regression results before using the new build. Use app.seed only for an empty development schema. Keep DDL privileges out of runtime.

## Remediation and rollback

The synthetic incomplete schema stopped without an adopted revision. A reversed batch date and overlapping active assignments independently stopped at 001, retaining all offending rows. Resolve the reported counts with an authorized data owner, validate dates against enrollment and decisions, preserve evidence and rerun on a clean copy. There is no automatic deduplication. No conclusions about existing academy data follow from these fixtures.

MySQL DDL can commit independently. If an ALTER fails midway, stop and inspect both physical schema and revision. Restore to a separate clean schema or review an explicit forward repair before retrying. Never assume transactional DDL rollback. Only 003 ? 002 was exercised and is supported by the automated downgrade. It removes only the newly introduced date index. On a disposable rehearsal schema use alembic downgrade 002, verify existing records and reapply upgrade 003 before running the application. Revisions 001 and 002 intentionally reject destructive downgrades. For older software restore a verified pre-upgrade snapshot separately, validate counts and references and plan a controlled switch. Backup recovery and operational cutover were not exercised.

For subsequent changes, generate a new reviewed revision with alembic revision -m "description". Keep existing revisions immutable and test fresh, upgrade, conflicting data and safe rollback paths. Offline generation and blind autogeneration are not enabled.