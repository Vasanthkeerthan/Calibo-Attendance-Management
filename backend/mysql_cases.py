"""Executed only by mysql_lab.py, outside normal SQLite test discovery."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from threading import Barrier
from time import perf_counter

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from mysql_bench import workload, measure, queries

if os.environ.get("APP_ENV") != "test" or not os.environ.get("FRESH_API"):
    pytest.skip("Use mysql_lab.py to provision disposable schemas", allow_module_level=True)
for schema in ("FRESH", "LEGACY", "MODEL", "DIRTY", "WEB", "BENCH", "SMALL", "MEDIUM", "INCOMPLETE", "OVERLAP"):
    for kind in ("API", "DDL"):
        db_url = sa.engine.make_url(os.environ[schema + "_" + kind])
        if (db_url.host != "127.0.0.1" or db_url.database != "inc2_" + schema.lower()
                or db_url.username != (schema + kind).lower()):
            raise RuntimeError("Invalid test database")
if os.environ["DATABASE_URL"] != os.environ["FRESH_API"]:
    raise RuntimeError("Isolated API connection required")

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (Attendance, AttendanceAuditLog, Batch, Learner, LearnerBatch, LeaveApplication,
                        LeaveApproval, Notification, Trainer, TrainerBatch, User)
from app.security import hash_password, user_token
from app.services.common import academy_today, compute_attendance_summary
from app.services.calculation import Period


def test_connection():
    with sa.create_engine(os.environ["FRESH_API"]).connect() as conn:
        assert conn.scalar(sa.text("SELECT DATABASE()")) == "inc2_fresh"


def legacy(conn):
    for sql in Path("migrations/baseline.sql").read_text().split(";"):
        if sql.strip():
            conn.exec_driver_sql(sql)


def migrate(name, rev="head", rollback=False):
    config = Config("alembic.ini")
    config.attributes["url"] = os.environ[name + "_DDL"]
    (command.downgrade if rollback else command.upgrade)(config, rev)


def test_migrations():
    for name in ("FRESH", "LEGACY", "WEB"):
        engine = sa.create_engine(os.environ[name + "_DDL"])
        if name == "LEGACY":
            with engine.begin() as conn:
                legacy(conn)
                conn.exec_driver_sql("INSERT INTO system_settings(setting_key,setting_value) VALUES ('fixture','retain')")
        migrate(name)
        if name == "LEGACY":
            migrate(name, "002", True)
            assert "ix_attendance_day" not in {i["name"] for i in sa.inspect(engine).get_indexes("attendance")}
            migrate(name)
            with engine.connect() as conn:
                assert conn.exec_driver_sql("SELECT setting_value FROM system_settings").scalar() == "retain"
        assert "ix_attendance_day" in {i["name"] for i in sa.inspect(engine).get_indexes("attendance")}


@pytest.mark.parametrize("name,size", [("SMALL",10),("MEDIUM",100),("BENCH",1000)])
def test_bench(name, size):
    migrate(name, "002")
    with sa.create_engine(os.environ[name + "_DDL"]).connect() as conn:
        workload(conn, size)
        for label, sql in queries.items():
            measure(conn, size, label, sql)
        conn.commit()
        migrate(name)
        for label, sql in queries.items():
            measure(conn, size, "indexed-" + label, sql)

    probe = sa.create_engine(os.environ[name + "_API"])
    with sa.orm.Session(probe) as db:
        statements = []

        @sa.event.listens_for(probe, "before_cursor_execute")
        def count(*args):
            statements.append(1)

        start = perf_counter()
        period = Period(db, User(role="admin"), date(2026, 1, 1), date(2026, 3, 1), today=date(2026, 3, 1))
        assert len(period.rows()) == size and period.summary()["attendance_percentage"] == 100
        assert len(statements) == 5
        print("engine", size, len(statements), round((perf_counter()-start)*1000, 2))
    probe.dispose()



DAY = academy_today() - timedelta(days=academy_today().weekday() == 6)
START = DAY - timedelta(days=45)


@pytest.fixture(scope="module")
def academy():
    assert engine.url.database == "inc2_fresh" and engine.url.host == "127.0.0.1"
    assert engine.dialect.name == "mysql"
    if "users" not in sa.inspect(engine).get_table_names():
        migrate("FRESH")
    secret = token_urlsafe(24)
    digest = hash_password(secret)
    identities = {}
    with SessionLocal.begin() as db:
        for i in range(1, 4):
            db.add(Batch(batch_code=f"B{i}", batch_name=f"Batch{i}", course_name="Fixture",
                         start_date=START, end_date=DAY + timedelta(days=100)))
        db.flush()
        for i, role in enumerate(["admin", "trainer", "trainer"] + ["learner"] * 24):
            u = User(username=f"user{i}", email=f"acct{i}@example.com", role=role, password_hash=digest)
            db.add(u)
            db.flush()
            identities[i] = {"Authorization": "Bearer " + user_token(u)}
            if role == "trainer":
                trainer = Trainer(user_id=u.id, trainer_code=f"T{i}", full_name="Trainer", mobile="000")
                db.add(trainer)
                db.flush()
                db.add(TrainerBatch(trainer_id=trainer.id, batch_id=i, assigned_at=datetime.combine(START, datetime.min.time())))
            if role == "learner":
                learner = Learner(user_id=u.id, learner_code=f"L{i-2}", full_name="Synthetic",
                                  joining_date=START, mobile="000")
                db.add(learner)
                db.flush()
                db.add(LearnerBatch(learner_id=learner.id, batch_id=1, assigned_date=START))
    response = TestClient(app).post("/api/auth/login", json={"identifier": "user0", "password": secret})
    assert response.status_code == 200
    return identities


def request(headers, path, method="POST", **kwargs):
    with TestClient(app) as client:
        return client.request(method, "/api/" + path, headers=headers, **kwargs)


def race(first, second):
    # Both requests must reach the contested parent lock on different MySQL connections.
    gate = Barrier(2, timeout=10)
    connections = set()

    def synchronize(conn, cursor, statement, params, context, many):
        if "FROM learners" in statement and statement.endswith("FOR UPDATE"):
            connections.add(conn.connection.driver_connection.thread_id())
            gate.wait()

    sa.event.listen(engine, "before_cursor_execute", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(f) for f in (first, second)]
            results = sorted(j.result().status_code for j in jobs)
        assert len(connections) == 2
        print("race", results)
        return results
    finally:
        sa.event.remove(engine, "before_cursor_execute", synchronize)


def mark(auth, *ids):
    return request(auth, "attendance/mark", json=dict(batch_id=1, attendance_date=str(DAY),
                   records=[dict(learner_id=i, status="Present") for i in ids]))


def leave(learner):
    with SessionLocal.begin() as db:
        row = LeaveApplication(learner_id=learner, batch_id=1, reason="Synthetic", from_date=DAY, to_date=DAY)
        db.add(row)
        db.flush()
        return row.id


def decide(auth, key, action="Approved"):
    return request(auth, f"leaves/{key}/decision", json=dict(action=action))


@pytest.mark.parametrize("ids", [(1,), (2, 3)])
def test_simultaneous_mark(academy, ids):
    assert race(lambda: mark(academy[0], *ids), lambda: mark(academy[1], *reversed(ids))) == [200, 200]
    with SessionLocal() as db:
        assert db.query(Attendance).filter(Attendance.learner_id.in_(ids)).count() == len(ids)


def test_import_and_corrections(academy):
    data = f"learner_code,batch_name,attendance_date,status\nL4,Batch1,{DAY},Present"
    def upload():
        return request(academy[1], "attendance/import", files={"file": ("lab.csv", data)})
    assert race(upload, upload) == [200, 200]
    with SessionLocal() as db:
        key = db.query(Attendance).filter_by(learner_id=4).one().id

    def correct(status):
        return request(academy[0], f"attendance/{key}", method="PUT", json=dict(status=status, reason="Synthetic"))
    assert race(lambda: correct("Late"), lambda: correct("Absent")) == [200, 200]
    with SessionLocal() as db:
        a, b = db.query(AttendanceAuditLog).filter_by(attendance_id=key).order_by(AttendanceAuditLog.id).all()
        assert a.old_status == "Present" and a.new_status == b.old_status
        assert b.new_status == db.get(Attendance, key).status


@pytest.mark.parametrize("i,other", [(5,"Approved"), (6,"Rejected"), (7,"Cancelled"), (8,"Overlap")])
def test_contested_decisions(academy, i, other):
    key = leave(i)
    second = leave(i) if other == "Overlap" else key
    def competitor():
        if other == "Cancelled":
            return request(academy[i+2], f"leaves/{key}/cancel")
        return decide(academy[1], second, "Approved" if other == "Overlap" else other)
    assert race(lambda: decide(academy[0], key), competitor) == [200, 409]
    with SessionLocal() as db:
        action = db.query(LeaveApproval).filter(LeaveApproval.leave_application_id.in_([key, second])).one()
        assert db.get(LeaveApplication, action.leave_application_id).status == action.action
        assert decide(academy[0], action.leave_application_id).status_code == 409
        assert db.query(Attendance).filter_by(learner_id=i).count() == int(action.action == "Approved")
        assert db.query(Notification).filter_by(user_id=i+3).count() == int(action.action != "Cancelled")


def test_approval_during_mark(academy):
    key = leave(9)
    assert race(lambda: mark(academy[0], 9), lambda: decide(academy[1], key)) in ([200, 200], [200, 409])
    with SessionLocal() as db:
        a = db.query(Attendance).filter_by(learner_id=9).one()
        assert (a.status, a.leave_application_id) == ("On Leave", key)
        assert mark(academy[0], 9).status_code == 409


def test_transfer(academy):
    def transfer(b):
        return request(academy[0], "learners/10/transfer-batch", json=dict(batch_id=b))
    assert race(lambda: transfer(2), lambda: transfer(3)) == [200, 409]
    with SessionLocal() as db:
        old, new = db.query(LearnerBatch).filter_by(learner_id=10).order_by(LearnerBatch.id).all()
        assert new.is_active and not old.is_active and old.end_date < new.assigned_date
    with SessionLocal.begin() as db:
        db.add(Attendance(learner_id=15, batch_id=1, attendance_date=date.today(), status="Late", marked_by=1))
        db.add(Attendance(learner_id=16, batch_id=1, attendance_date=date.today()-timedelta(days=2),
                          status="Present", marked_by=1))
    assert request(academy[0], "learners/15/transfer-batch", json=dict(batch_id=2)).status_code == 409
    assert request(academy[0], "learners/16/transfer-batch", json=dict(batch_id=2)).status_code == 200
    with SessionLocal() as db:
        assert db.query(Attendance).filter_by(learner_id=16).one().batch_id == 1
        assert db.query(LearnerBatch).filter_by(learner_id=15).one().is_active


def test_failed_sync_rollback(academy):
    key = leave(11)
    def fail(conn, cursor, statement, params, context, many):
        if statement.startswith("INSERT INTO attendance "):
            raise sa.exc.IntegrityError("synthetic", {}, ValueError("synthetic"))
    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        result = decide(academy[0], key)
        assert result.status_code == 409 and "synthetic" not in result.text
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    with SessionLocal() as db:
        assert db.get(LeaveApplication, key).status == "Pending"
        assert not db.query(LeaveApproval).filter_by(leave_application_id=key).count()
        assert not db.query(Notification).filter_by(user_id=14).count()
        assert not db.query(Attendance).filter_by(learner_id=11).count()


def test_constraint_rollback_and_disconnect(academy):
    with engine.connect() as conn:
        assert conn.get_isolation_level() == "READ COMMITTED"
        def insert(learner, day, status="Present"):
            conn.exec_driver_sql("INSERT INTO attendance (learner_id,batch_id,attendance_date,status,marked_by) "
                                 "VALUES (%s,1,%s,%s,1)", (learner, day, status))
        for bad in [(12, DAY), (999, DAY), (13, DAY, "Invalid"), (13, "2026-02-30")]:
            with pytest.raises(sa.exc.DBAPIError):
                insert(12, DAY)
                insert(*bad)
            conn.rollback()
        for sql in ("INSERT INTO learner_batches(learner_id,batch_id,assigned_date) VALUES(12,2,CURDATE())",
                    "UPDATE learner_batches SET end_date='2000-01-01' WHERE learner_id=12"):
            with pytest.raises(sa.exc.DBAPIError):
                conn.exec_driver_sql(sql)
            conn.rollback()
        insert(12, DAY)
        conn.invalidate()  # close this lab connection without COMMIT
        conn.rollback()
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM attendance WHERE learner_id=12").scalar() == 0


def test_mysql_scope_and_reports(academy):
    for path in ("learners/1/batch-history", "reports/individual?learner_id=1",
                 "reports/export?report_type=individual&format=xlsx&learner_id=1"):
        assert request(academy[2], path, "GET").status_code == 403
        assert request(academy[1], path, "GET").status_code == 200
    assert request(academy[3], "reports/individual?learner_id=2", "GET").status_code == 403
    assert request({}, "attendance/history", "GET").status_code == 401
    for role, path in [(0,"admin/dashboard"), (1,"trainer/dashboard"), (3,"learner/dashboard"),
                       (0,f"reports/monthly?batch_id=1&month={DAY.month}&year={DAY.year}"),
                       (1,"reports/batch-summary"), (1,"attendance/history"), (1,"attendance/audit-logs"),
                       (3,"notifications"), (1,"leaves"), (1,"reports/individual?learner_id=1")]:
        statements = []
        def counted(conn, cursor, statement, params, context, many):
            statements.append(statement.split()[0])
        sa.event.listen(engine, "before_cursor_execute", counted)
        try:
            start = perf_counter()
            assert request(academy[role], path, "GET").status_code == 200
            print(path, len(statements), round((perf_counter()-start)*1000, 2))
        finally:
            sa.event.remove(engine, "before_cursor_execute", counted)


def test_formula(academy):
    with SessionLocal.begin() as db:
        for offset, status in enumerate(["Present"]*16 + ["Late"]*2 + ["Absent"]*2 + ["On Leave"]*2):
            db.add(Attendance(learner_id=14, batch_id=1, attendance_date=START+timedelta(days=offset),
                              marked_by=1, status=status))
    with SessionLocal() as db:
        summary = compute_attendance_summary(db.query(Attendance).filter_by(learner_id=14).all(), 22)
        assert summary["countable_working_days"] == 20 and summary["attendance_percentage"] == 90

def test_schema_parity(academy):
    model = sa.create_engine(os.environ["MODEL_DDL"])
    Base.metadata.create_all(model)
    a, b = sa.inspect(model), sa.inspect(engine)
    assert set(a.get_table_names()) == set(b.get_table_names()) - {"alembic_version"}
    for name in a.get_table_names():
        def signature(inspector):
            def column(c):
                return (c["name"], str(c["type"].compile(dialect=model.dialect)),
                        c["nullable"], bool(c.get("computed")))
            return (sorted(map(column, inspector.get_columns(name))),
                    inspector.get_pk_constraint(name)["constrained_columns"],
                    sorted((fk["constrained_columns"], fk["referred_table"], fk["referred_columns"],
                            fk["options"].get("ondelete")) for fk in inspector.get_foreign_keys(name)),
                    sorted((idx["column_names"], idx["unique"]) for idx in inspector.get_indexes(name)),
                    sorted(c["name"] for c in inspector.get_check_constraints(name)))
        if signature(a) != signature(b):
            raise AssertionError(f"Review {name}: {signature(a)} != {signature(b)}")


def test_dirty_migration_stops():
    db = sa.create_engine(os.environ["DIRTY_DDL"])
    with db.begin() as conn:
        legacy(conn)
        conn.exec_driver_sql("""INSERT INTO batches(batch_code,batch_name,course_name,start_date,end_date)
            VALUES ('X','Synthetic','Test','2026-12-01','2026-01-01')""")
    with pytest.raises(RuntimeError, match="Remediation required"):
        migrate("DIRTY")
    with db.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM batches").scalar() == 1
        assert conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == "001"


def test_bulk_conflict_and_approval_audit(academy):
    assert mark(academy[0], 17).status_code == 200
    assert decide(academy[0], leave(17)).status_code == 200
    assert mark(academy[0], 18, 17).status_code == 409
    with SessionLocal() as db:
        assert not db.query(Attendance).filter_by(learner_id=18).count()
        rec = db.query(Attendance).filter_by(learner_id=17).one()
        log = db.query(AttendanceAuditLog).filter_by(attendance_id=rec.id).one()
        assert (log.old_status, log.new_status, log.changed_by) == ("Present", "On Leave", 1)


def test_mysql_auth_and_import(academy):
    for i in (2, 3):
        data = f"learner_code,batch_name,attendance_date,status\nL19,Batch1,{DAY},Present"
        r = request(academy[i], "attendance/import", files={"file": ("test.csv", data)})
        assert r.status_code == 403
    results = [request({}, "auth/forgot-password", json={"email": email}).json()
               for email in ("acct0@example.com", "notregistered@example.com")]
    assert results[0] == results[1] and set(results[0]) == {"message"}
    with SessionLocal() as db:
        assert not db.query(Attendance).filter_by(learner_id=19).count()
        assert db.get(User, 1).reset_token is None
        u = db.get(User, 23)
        pwd = token_urlsafe()
        u.password_hash = hash_password(pwd)
        old = {"Authorization": "Bearer " + user_token(u)}
        db.commit()
    r = request(old, "auth/change-password", json={"current_password": pwd, "new_password": token_urlsafe()})
    assert r.status_code == 200
    assert request(old, "auth/me", "GET").status_code == 401


def test_membership_and_duplicate_batch_input(academy):
    data = dict(batch_id=2, attendance_date=str(DAY), records=[dict(learner_id=20, status="Present")])
    assert request(academy[0], "attendance/mark", json=data).status_code == 403
    data["batch_id"] = 1
    data["records"] *= 2
    assert request(academy[0], "attendance/mark", json=data).status_code == 409
    with SessionLocal() as db:
        assert not db.query(Attendance).filter_by(learner_id=20).count()


def test_concurrent_request_retry(academy):
    day = date.today() + timedelta(days=5)
    def submit():
        return request(academy[23], "leaves", data=dict(leave_type="Full Day", from_date=str(day),
                       to_date=str(day), reason="Retry fixture"))
    assert race(submit, submit) == [200, 409]
    with SessionLocal() as db:
        row = db.query(LeaveApplication).filter_by(learner_id=21).one()
        assert db.query(Notification).filter_by(reference_id=row.id, type="leave_submitted").count() == 2


def test_failed_transfer_restores_active_assignment(academy):
    def fail(conn, cursor, statement, params, context, many):
        if statement.startswith("INSERT INTO learner_batches"):
            raise sa.exc.IntegrityError("synthetic", {}, ValueError("synthetic"))
    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        r = request(academy[0], "learners/22/transfer-batch", json=dict(batch_id=2))
        assert r.status_code == 409
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    with SessionLocal() as db:
        row = db.query(LearnerBatch).filter_by(learner_id=22).one()
        assert row.is_active and row.end_date is None and row.batch_id == 1


def test_incomplete_baseline_rejected():
    with sa.create_engine(os.environ["INCOMPLETE_DDL"]).begin() as conn:
        conn.exec_driver_sql("CREATE TABLE users(id INT PRIMARY KEY)")
    with pytest.raises(RuntimeError, match="Unexpected or incomplete schema"):
        migrate("INCOMPLETE")
    with sa.create_engine(os.environ["INCOMPLETE_DDL"]).connect() as conn:
        assert not conn.exec_driver_sql("SELECT version_num FROM alembic_version").all()


def test_duplicate_membership_remediation():
    with sa.create_engine(os.environ["OVERLAP_DDL"]).connect() as conn:
        legacy(conn)
        workload(conn, 2)
        conn.exec_driver_sql("INSERT INTO learner_batches(learner_id,batch_id,assigned_date) VALUES(1,1,'2026-01-02')")
        conn.commit()
    with pytest.raises(RuntimeError, match="active duplicates"):
        migrate("OVERLAP")
    with sa.create_engine(os.environ["OVERLAP_DDL"]).connect() as conn:
        assert conn.exec_driver_sql("SELECT count(*) FROM learner_batches WHERE learner_id=1").scalar() == 2


def test_mysql_calculation_and_files(academy, monkeypatch):
    from calculation_checks import check_reports
    check_reports(engine, monkeypatch)


def test_sync_insert_and_half_day(academy):
    for lid, kind in [(23, "Full Day"), (24, "Half Day")]:
        with SessionLocal.begin() as db:
            row = LeaveApplication(learner_id=lid, batch_id=1, leave_type=kind, reason="Fixture",
                                   from_date=DAY, to_date=DAY)
            db.add(row)
            db.flush()
            key = row.id
        assert decide(academy[0], key).status_code == 200
        assert decide(academy[0], key).status_code == 409
        assert mark(academy[0], lid).status_code == 409
        with SessionLocal() as db:
            rows = db.query(Attendance).filter_by(learner_id=lid, attendance_date=DAY).all()
            if kind == "Full Day":
                assert len(rows) == 1 and rows[0].leave_application_id == key
                log = db.query(AttendanceAuditLog).filter_by(attendance_id=rows[0].id).one()
                assert log.old_status is None and log.new_status == "On Leave"
            else:
                assert not rows
                s = Period(db, db.get(User, 1), DAY, DAY, learner_id=lid).summary()
                assert s["half_days"] == 1 and s["attendance_percentage"] is None
