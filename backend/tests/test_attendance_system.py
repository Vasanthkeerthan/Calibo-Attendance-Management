from datetime import date, datetime, timedelta
import io
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import Attendance, AttendanceAuditLog, Batch, Holiday, Learner, LearnerBatch, LeaveApplication, Trainer, TrainerBatch, User
from app.security import hash_password
from app.services.common import compute_attendance_summary, ensure_default_settings


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_calibo.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Seed minimal deterministic test entities
    with TestingSessionLocal() as db:
        ensure_default_settings(db)
        admin_u = User(username="admin", email="admin@calibo.ai", password_hash=hash_password("Admin@123"), role="admin", is_active=True)
        tr1_u = User(username="trainer1", email="t1@calibo.ai", password_hash=hash_password("Trainer@123"), role="trainer", is_active=True)
        tr2_u = User(username="trainer2", email="t2@calibo.ai", password_hash=hash_password("Trainer@123"), role="trainer", is_active=True)
        lrn_u = User(username="learner1", email="l1@calibo.ai", password_hash=hash_password("Learner@123"), role="learner", is_active=True)
        db.add_all([admin_u, tr1_u, tr2_u, lrn_u])
        db.flush()

        tr1 = Trainer(user_id=tr1_u.id, trainer_code="TRN-001", full_name="Trainer One", mobile="9999900001", status="Active")
        tr2 = Trainer(user_id=tr2_u.id, trainer_code="TRN-002", full_name="Trainer Two", mobile="9999900002", status="Active")
        lrn = Learner(user_id=lrn_u.id, learner_code="LRN-001", full_name="Learner One", mobile="9999900003", joining_date=date.today() - timedelta(days=20), status="Active")
        b1 = Batch(batch_code="BAT-001", batch_name="DIET Path-1 Batch-1", course_name="Python AI", start_date=date.today() - timedelta(days=20), end_date=date.today() + timedelta(days=60), status="Active")
        b2 = Batch(batch_code="BAT-002", batch_name="AI Academy Batch-1", course_name="GenAI", start_date=date.today() - timedelta(days=20), end_date=date.today() + timedelta(days=60), status="Active")
        db.add_all([tr1, tr2, lrn, b1, b2])
        db.flush()

        db.add(TrainerBatch(trainer_id=tr1.id, batch_id=b1.id, is_active=True,
                            assigned_at=datetime.combine(b1.start_date, datetime.min.time())))
        db.add(TrainerBatch(trainer_id=tr2.id, batch_id=b2.id, is_active=True))
        db.add(LearnerBatch(learner_id=lrn.id, batch_id=b1.id, assigned_date=date.today() - timedelta(days=20), is_active=True))
        db.commit()

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


def _login(client: TestClient, identifier: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_brd_attendance_percentage_formula():
    """Verify exact BRD Section 5.6 example: 22 working, 16 present, 2 late, 2 absent, 2 approved leave -> 90%."""
    records = (
        [Attendance(status="Present")] * 16
        + [Attendance(status="Late")] * 2
        + [Attendance(status="Absent")] * 2
        + [Attendance(status="On Leave")] * 2
    )
    summary = compute_attendance_summary(records, total_working_days=22)
    assert summary["countable_working_days"] == 20
    assert summary["attendance_percentage"] == 90.0


def test_rbac_trainer_isolation_and_learner_restrictions(client: TestClient):
    trainer2_hdrs = _login(client, "t2@calibo.ai", "Trainer@123")
    learner_hdrs = _login(client, "l1@calibo.ai", "Learner@123")

    # Trainer 2 should not see Batch 1 (assigned only to Trainer 1)
    res = client.get("/api/batches", headers=trainer2_hdrs)
    assert res.status_code == 200
    assert all(b["batch_code"] != "BAT-001" for b in res.json())

    # Trainer 2 cannot mark attendance for Batch 1
    mark_res = client.post(
        "/api/attendance/mark",
        headers=trainer2_hdrs,
        json={"batch_id": 1, "attendance_date": date.today().isoformat(), "records": [{"learner_id": 1, "status": "Present"}]},
    )
    assert mark_res.status_code == 403

    # Learner cannot create batches or mark attendance
    assert client.post("/api/batches", headers=learner_hdrs, json={"batch_name": "X", "course_name": "Y", "start_date": "2026-01-01", "end_date": "2026-02-01"}).status_code == 403
    assert client.post("/api/attendance/mark", headers=learner_hdrs, json={"batch_id": 1, "attendance_date": date.today().isoformat(), "records": []}).status_code == 403


def test_leave_approval_syncs_attendance_and_prevents_overlap_and_overwrite(client: TestClient):
    learner_hdrs = _login(client, "l1@calibo.ai", "Learner@123")
    trainer1_hdrs = _login(client, "t1@calibo.ai", "Trainer@123")

    # Pick a weekday (non-Sunday) for leave
    leave_day = date.today() + timedelta(days=1)
    if leave_day.weekday() == 6:
        leave_day += timedelta(days=1)

    # Learner applies for leave
    apply_res = client.post(
        "/api/leaves",
        headers=learner_hdrs,
        data={
            "leave_type": "Full Day",
            "from_date": leave_day.isoformat(),
            "to_date": leave_day.isoformat(),
            "reason": "Medical checkup",
        },
    )
    assert apply_res.status_code == 200, apply_res.text
    leave_id = apply_res.json()["id"]
    assert apply_res.json()["status"] == "Pending"

    # Trainer approves leave
    dec_res = client.post(
        f"/api/leaves/{leave_id}/decision",
        headers=trainer1_hdrs,
        json={"action": "Approved", "remarks": "Approved by trainer"},
    )
    assert dec_res.status_code == 200, dec_res.text
    assert dec_res.json()["status"] == "Approved"

    # Overlapping leave must be rejected
    overlap_res = client.post(
        "/api/leaves",
        headers=learner_hdrs,
        data={
            "leave_type": "Full Day",
            "from_date": leave_day.isoformat(),
            "to_date": leave_day.isoformat(),
            "reason": "Duplicate leave",
        },
    )
    assert overlap_res.status_code == 400

    # Attendance sheet should reflect On Leave & locked_by_leave
    sheet_res = client.get(
        f"/api/attendance/sheet?batch_id=1&attendance_date={leave_day.isoformat()}",
        headers=trainer1_hdrs,
    )
    assert sheet_res.status_code == 200
    row = sheet_res.json()["learners"][0]
    assert row["status"] == "On Leave"
    assert row["locked_by_leave"] is True

    # Trainer cannot overwrite approved On Leave with Absent
    overwrite_res = client.post(
        "/api/attendance/mark",
        headers=trainer1_hdrs,
        json={
            "batch_id": 1,
            "attendance_date": leave_day.isoformat(),
            "records": [{"learner_id": 1, "status": "Absent"}],
        },
    )
    assert overwrite_res.status_code == 400

    # Learner received notification
    notif_res = client.get("/api/notifications", headers=learner_hdrs)
    assert notif_res.status_code == 200
    assert notif_res.json()["unread_count"] >= 1


def test_attendance_marking_correction_audit_and_batch_transfer(client: TestClient):
    admin_hdrs = _login(client, "admin", "Admin@123")
    trainer1_hdrs = _login(client, "t1@calibo.ai", "Trainer@123")

    # Preserve an unambiguous transfer day with no existing attendance.
    mark_day = date.today() - timedelta(days=1)
    if mark_day.weekday() == 6:
        mark_day -= timedelta(days=1)

    # Mark Present
    mark_res = client.post(
        "/api/attendance/mark",
        headers=trainer1_hdrs,
        json={
            "batch_id": 1,
            "attendance_date": mark_day.isoformat(),
            "records": [{"learner_id": 1, "status": "Present"}],
        },
    )
    assert mark_res.status_code == 200

    # Fetch history and correct to Late
    hist = client.get("/api/attendance/history", headers=trainer1_hdrs).json()
    att_id = hist[0]["id"]

    corr_res = client.put(
        f"/api/attendance/{att_id}",
        headers=trainer1_hdrs,
        json={"status": "Late", "reason": "Joined 15 mins late due to transit"},
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["status"] == "Late"

    # Verify audit log exists
    logs = client.get("/api/attendance/audit-logs", headers=admin_hdrs).json()
    assert len(logs) == 1
    assert logs[0]["old_status"] == "Present"
    assert logs[0]["new_status"] == "Late"

    # Transfer learner to Batch 2 and verify batch history is preserved
    tr_res = client.post("/api/learners/1/transfer-batch", headers=admin_hdrs, json={"batch_id": 2})
    assert tr_res.status_code == 200
    assert tr_res.json()["batch_id"] == 2

    bh = client.get("/api/learners/1/batch-history", headers=admin_hdrs).json()
    assert len(bh) == 2
    assert sum(1 for item in bh if item["is_active"]) == 1


def test_attendance_excel_import_and_report_export(client: TestClient):
    admin_hdrs = _login(client, "admin", "Admin@123")

    wb = Workbook()
    ws = wb.active
    ws.append(["learner_code", "batch_name", "attendance_date", "status", "remarks"])
    day = date.today() - timedelta(days=2)
    d_str = (day - timedelta(days=int(day.weekday() == 6))).isoformat()
    ws.append(["LRN-001", "DIET Path-1 Batch-1", d_str, "Present", "Imported sheet"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    imp = client.post(
        "/api/attendance/import",
        headers=admin_hdrs,
        files={"file": ("att.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert imp.status_code == 200, imp.text
    assert imp.json()["imported"] == 1

    exp_xlsx = client.get(
        f"/api/reports/export?report_type=monthly&format=xlsx&batch_id=1&month={date.today().month}&year={date.today().year}",
        headers=admin_hdrs,
    )
    assert exp_xlsx.status_code == 200
    assert "spreadsheetml" in exp_xlsx.headers["content-type"]

    exp_csv = client.get("/api/reports/export?report_type=weekly&format=csv", headers=admin_hdrs)
    assert exp_csv.status_code == 200
    assert "text/csv" in exp_csv.headers["content-type"]
