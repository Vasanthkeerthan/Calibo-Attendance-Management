# MySQL integration evidence ? 20 December 2026

**Final run** ? backend/mysql_lab.py --browser completed successfully. 27 MySQL tests passed, 0 failed, 0 skipped in 11.36 s. The separate existing SQLite suite passed 15, failed 0, skipped 0 in 23.43 s. Both showed the Starlette/httpx TestClient deprecation warning. No production or existing local academy schema accessed.

## Environment

Windows, MySQL Community Server 8.0.46, InnoDB, loopback 127.0.0.1, temporary port, X protocol and local infile off. Server timezone +00:00, utf8mb4, utf8mb4_unicode_ci. Server default REPEATABLE-READ. Application connections verified READ COMMITTED, UTC session initialization and five-second lock wait setting. SQL mode was ONLY_FULL_GROUP_BY, STRICT_TRANS_TABLES, NO_ZERO_IN_DATE, NO_ZERO_DATE, ERROR_FOR_DIVISION_BY_ZERO, NO_ENGINE_SUBSTITUTION. Alembic 1.20.1 was already installed. Dedicated local schemas separated DDL, ORM comparison, legacy upgrade, adverse fixtures, web workflows and three benchmark sizes.

## Functional evidence

The lab used separate TestClient instances in two worker threads. A barrier at the first learner SELECT FOR UPDATE required two distinct MySQL connection IDs. This synchronizes competing writes without sleeps. Tests inspect committed state with fresh sessions. Each race was run with two requests. No statistical stress-test claim is made.

|Case|Observed result|
|---|---|
|Single and reversed-order two-row marks|Both callers 200 in each case, one attendance per key. Repeated identical submissions act as upserts.|
|Duplicate import and competing corrections|Two 200 imports, one record. Two 200 corrections. The audit chain connects original status, intermediate value and committed final status.|
|Approve twice, approve versus reject, approve versus cancel, approve overlapping requests|Each race returned 200 and 409. Exactly one action, matching terminal state, attendance only for approval, one learner decision notification except cancellation. Replay returned 409.|
|Mark during approval|Final run returned 200 and 409. Earlier runs also observed both 200 when the mark committed first. Final state was always one linked On Leave row. Subsequent direct mark rejected.|
|Duplicate pending submission|200 and 409, one pending request, one assigned trainer alert and one admin alert.|
|Transfers to competing targets|200 and 409. Exactly one active link and disjoint dates. Existing transfer-day mark blocked movement. Earlier attendance stayed on the old batch.|
|Failure recovery|Injected SQLAlchemy integrity failures at attendance sync and new assignment insert restored pending state or original membership. No leaked approval, attendance or notification. Protected bulk conflict left no first-row insertion.|
|Engine constraints|Real duplicate, unknown FK, illegal status, invalid date, duplicate active link and reversed interval rejected. Multi-row transactions rolled back. Invalidating a lab connection before commit left no new attendance on reconnect. No live outage or post-commit disconnect simulated.|
|Schema and migration|Fresh 003, frozen legacy upgrade, retained sentinel, 003?002?003, reflected ORM parity, incomplete schema refusal, two dirty-data stops. No arbitrary production schema upgrade or backup restore claimed.|
|Authorization and reports|Login, public recovery suppression, prior session revocation, unassigned history/report/XLSX denials, learner ownership, unauthorized import, scoped staff access, three dashboards, report and activity reads. Browser tested real attachment download.|
|BRD ?5.6|22 synthetic stored statuses including 16 present, 2 late, 2 absent, 2 leave produced 20 countable and 90%. This tests arithmetic independently of eligibility policy.|

**Iteration history.** The initial expanded run produced 17 passes and one failure because the Sunday transfer test used a Saturday mark. Separate earlier-day and same-day fixtures fixed the assertion. A later 26-pass run had one fixture failure because its workload helper committed inside a managed transaction. Explicit connection ownership corrected that fixture. Neither failure was skipped. Final counts above cover the expanded suite once.

## Performance

backend/mysql_bench.py builds one synthetic batch, 60 dates per learner and 10, 100 or 1,000 learners. SQLAlchemy measured median milliseconds of seven local SELECT executions including row retrieval, before and after revision 003. EXPLAIN measured simple access paths, without browser or network latency. Each pair is before ? after.

|Attendance rows|Date only|Batch and date|One learner|Newest 500|
|---:|---:|---:|---:|---:|
|600|1.116 ? 0.615|0.674 ? 0.662|1.556 ? 1.238|5.822 ? 6.660|
|6,000|4.725 ? 2.245|1.588 ? 2.081|1.398 ? 1.098|10.232 ? 10.533|
|60,000|22.993 ? 9.207|10.391 ? 9.702|1.386 ? 1.675|29.965 ? 5.896|

At 60,000 rows the date filter moved from ALL with 59,976 estimated rows to ref with 1,000. Latest 500 changed from ALL to an index scan estimated at 500. The two smaller history queries retained full scans and got slightly slower. Batch/date kept idx_att_batch_date. Single learner kept the composite unique index. Some control queries slowed, so these results support the date index for specific paths only. No write-cost benchmark was performed.

On the separate 24-learner API fixture, one request per path yielded the following statement counts and elapsed milliseconds including local TestClient setup. Admin dropped from 23 statements to 10 through grouped roster counts and reusing attendance rows. The trainer leave list dropped from 25 to 5 through eager loading.

|Path|Statements|ms|
|---|---:|---:|
|Admin dashboard|10|33.33|
|Trainer dashboard|14|39.80|
|Learner dashboard|7|23.29|
|Monthly report|5|20.56|
|Batch summary|9|25.46|
|Individual report|12|24.05|
|Attendance history|5|21.45|
|Audit history|4|22.43|
|Notifications|3|20.85|
|Trainer leave list|5|29.66|

Trainer dashboard and batch summary still repeat scope, count and attendance queries per batch. History and log caps need pagination. Large exports, multi-batch traffic and contention under sustained load remain unmeasured. These results describe the lab only.