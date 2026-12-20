# Increment 2 ? MySQL integration and reliability

20 December 2026 ? feature/academy-intelligence-v2

## Executive decision

The synthetic MySQL integration gate passed. The changes are local. The next review should settle the remaining attendance and leave policies before implementing Increment 3. No production readiness or complete compliance claim is made.

Origin was fetched. Both remote branches were at b11a68c with no divergent teammate commits. The Increment 1 checkpoint is **34f2dffb9542173c779c3378cad1f5c318297d83**, containing reviewed source and audit material only. Pre-checkpoint backend tests, browser workflows, type checking, build, scan and layout checks passed. No credential or internal DOCX was staged. The official BRD remains untracked. Increment 2 is unstaged and uncommitted. No push, merge or history rewrite.

## Verification status

|Status|Result|
|---|---|
|Fully verified within lab scope|MySQL 8.0.46 loopback, fresh schema and frozen SQL upgrade, index downgrade and re-upgrade, sentinel preservation, parity checks, invalid baselines, FK and uniqueness failures, real independent-session races, rollback and successful three-role web workflow.|
|Partially verified|Operational migration, synthetic performance, wider authorization matrix, activity retention and historical reporting. No actual academy database was accessed.|
|Implemented but not independently verified across deployments|Five-second lock wait setting, generic timeout handling, migration template and guard behavior on other versions or configurations.|
|Blocked by unavailable infrastructure|Trusted email delivery remains unavailable. Public self-service reset stays disabled. No MySQL installation blocker.|
|Deferred pending policy clarification|Half-day calculation, pending leave, missing marks, zero countable days, transfer-day ownership, historical trainer entitlement, business-day timezone and attendance targets/risk thresholds.|

## Results

- [MySQL evidence](MYSQL_INTEGRATION_REPORT.md) records SQL mode, UTC and character configuration, independent-session barriers, actual response pairs, failed attempts, timings and remediation tests. Final MySQL run passed 27 of 27 in 11.36 s. SQLite passed 15 of 15 in 23.43 s. Neither suite skipped tests. Existing Starlette/httpx deprecation remains.
- The MySQL browser run passed Admin, Trainer and Learner login and workflow assertions including attachment, decision, marking and correction, reports and downloads, imports, pending cancellation, password change, recovery guidance, role guards, themes and retry. The frontend application, routes, dashboard styles, assets and branding are unchanged. Only the verification harness changed.
- TypeScript no-emit check passed. The Vite production build completed in 13.71 s with 37 JS files, 1,005,072 bytes total, 294.26 kB entry and 92.11 kB gzip. Deferred ApexCharts remains 575.33 kB with the existing size warning. These measurements were taken before the checkpoint on the unchanged frontend source. No application JS was subsequently edited.
- Automated SQLite-backed browser checks repeated during this increment yielded 32 axe results with no reported violations and 37 temporary captures. Layout assertions passed at 1920?1080, 1440?900, 1280?800, 1024?768, 768?1024, 390?844 and 360?800. Capture paths were redirected to temporary folders. No formal accessibility certification or all-device claim.
- The final 60,000-row run reduced median date-only retrieval from 22.993 to 9.207 ms and the latest-500 probe from 29.965 to 5.896 ms. Some smaller probes slowed. Admin dashboard statements fell from 23 to 10 and trainer leave list from 25 to 5. These results describe synthetic workloads.
- The [matrix](BRD_COMPLIANCE_MATRIX.md) retains 65 rows. FR-08/09/10 move to partial. Four FRs remain incorrect, eleven partial and five implemented without complete verification. BR-06 was verified for the unique learner/batch/date invariant. The stored-status 90% test does not verify historical denominators.

## Implementation inventory

New backend files include alembic.ini, migrations/{env.py,script.py.mako,baseline.sql,versions/v001.py,versions/v002.py,versions/v003.py}, app/services/transactions.py, mysql_lab.py, mysql_cases.py and mysql_bench.py. Updated app/{database.py,main.py,models/entities.py,routers/admin.py,routers/attendance.py,routers/leaves.py,schemas.py,seed.py,services/common.py}, tests/test_attendance_system.py and frontend/verify.py. The existing SQLite correction fixture marks the preceding working day to leave the transfer date unambiguous. The new MySQL tests cover the blocked same-day case separately.

New documentation includes this report, [database design](DATABASE_DESIGN.md), [migration and rollback guide](DATABASE_MIGRATION_GUIDE.md) and [integration evidence](MYSQL_INTEGRATION_REPORT.md). Updated README.md, docs/schema.sql, diagrams.md, BRD_COMPLIANCE_MATRIX.md, GAP_ANALYSIS.md, IMPLEMENTATION_ROADMAP.md and SECURITY_REVIEW.md. No dependency additions. The original SQL table definitions are frozen in the baseline. The schema reference now runs read-only checks.

## Residual risk and next approval

MySQL DDL can commit independently. Only the newly added index rollback was rehearsed. Revisions 001 and 002 refuse destructive downgrade. No backup restore, legacy installation conversion, distributed lock testing or production traffic exercise was attempted. Privileged SQL can bypass application interval locks. Cascades, files outside SQL transactions, stale client edits, multi-batch query loops, generated code contention and ambiguity after a lost commit response remain. The temporary transfer safety restriction blocks ambiguous records and never moves historical attendance. Its date convention awaits approval.

Recommended Increment 3 scope is attendance and leave business-rule completion, including workday and eligibility parity, approved-leave corrections, half-day representation and an agreed input contract for the shared calculation service. No intelligence work has begun.