"""Tests for Phase 2: Submission tracker, activity centre, notifications, import preview, and scoped search."""
import io
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Learner,
    LearnerBatch,
    LeaveApplication,
    LeaveApproval,
    Trainer,
    TrainerBatch,
    User,
)
from app.security import hash_password, user_token
from app.services.common import academy_today


def _setup(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'ops.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)
    db = Session()
    today = academy_today()
    workday = today - timedelta(days=1 if today.weekday() == 0 else 0)
    if workday.weekday() == 6:
        workday -= timedelta(days=1)

    pw = hash_password("SynthPass123!")
    admin = User(username="adm", email="adm@synth.test", password_hash=pw, role="admin", is_active=True)
    t1_u = User(username="trn1", email="trn1@synth.test", password_hash=pw, role="trainer", is_active=True)
    l1_u = User(username="lrn1", email="lrn1@synth.test", password_hash=pw, role="learner", is_active=True)
    l2_u = User(username="lrn2", email="lrn2@synth.test", password_hash=pw, role="learner", is_active=True)
    db.add_all([admin, t1_u, l1_u, l2_u])
    db.flush()

    b1 = Batch(batch_code="BAT-001", batch_name="Alpha", course_name="AI", start_date=today - timedelta(days=30), end_date=today + timedelta(days=30), status="Active")
    b2 = Batch(batch_code="BAT-002", batch_name="Beta", course_name="ML", start_date=today - timedelta(days=30), end_date=today + timedelta(days=30), status="Active")
    db.add_all([b1, b2])
    db.flush()

    t1 = Trainer(user_id=t1_u.id, trainer_code="TRN-001", full_name="Trainer One", mobile="9000000001", status="Active")
    db.add(t1)
    db.flush()
    db.add(TrainerBatch(trainer_id=t1.id, batch_id=b1.id, is_active=True, assigned_at=datetime(2020, 1, 1)))

    l1 = Learner(user_id=l1_u.id, learner_code="LRN-001", full_name="Alice Alpha", mobile="9000000011", joining_date=today - timedelta(days=15), status="Active")
    l2 = Learner(user_id=l2_u.id, learner_code="LRN-002", full_name="Bob Beta", mobile="9000000012", joining_date=today - timedelta(days=15), status="Active")
    db.add_all([l1, l2])
    db.flush()
    db.add(LearnerBatch(learner_id=l1.id, batch_id=b1.id, assigned_date=today - timedelta(days=15), is_active=True))
    db.add(LearnerBatch(learner_id=l2.id, batch_id=b2.id, assigned_date=today - timedelta(days=15), is_active=True))

    att = Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=workday, status="Present", marked_by=admin.id)
    db.add(att)
    db.flush()
    db.add(AttendanceAuditLog(attendance_id=att.id, changed_by=admin.id, old_status="Absent", new_status="Present", reason="Corrected"))
    lv = LeaveApplication(learner_id=l1.id, batch_id=b1.id, leave_type="Full Day", from_date=today + timedelta(days=2), to_date=today + timedelta(days=2), reason="Family", status="Approved")
    db.add(lv)
    db.flush()
    db.add(LeaveApproval(leave_application_id=lv.id, acted_by=admin.id, action="Approved", remarks="OK"))
    db.commit()

    ctx = dict(
        eng=eng, Session=Session, workday=workday,
        adm_hdr={"Authorization": f"Bearer {user_token(admin)}"},
        trn_hdr={"Authorization": f"Bearer {user_token(t1_u)}"},
        lrn_hdr={"Authorization": f"Bearer {user_token(l1_u)}"},
        b1_id=b1.id, b2_id=b2.id,
    )
    db.close()
    return ctx


def test_operations_tracker_activity_search_and_notifications(tmp_path):
    ctx = _setup(tmp_path)

    def override():
        s = ctx["Session"]()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)

        # Submission tracker: Admin sees both batches (b1 Completed, b2 Pending on workday)
        r = client.get(f"/api/operations/submission-tracker?target_date={ctx['workday'].isoformat()}", headers=ctx["adm_hdr"])
        assert r.status_code == 200
        by_id = {b["batch_id"]: b for b in r.json()["batches"]}
        assert by_id[ctx["b1_id"]]["status"] == "Completed"
        assert by_id[ctx["b2_id"]]["status"] == "Pending"

        # Trainer sees only b1
        rt = client.get(f"/api/operations/submission-tracker?target_date={ctx['workday'].isoformat()}", headers=ctx["trn_hdr"])
        assert rt.status_code == 200
        assert [b["batch_id"] for b in rt.json()["batches"]] == [ctx["b1_id"]]

        # Learner denied tracker & activity centre
        assert client.get("/api/operations/submission-tracker", headers=ctx["lrn_hdr"]).status_code == 403
        assert client.get("/api/operations/activity-centre", headers=ctx["lrn_hdr"]).status_code == 403
        assert client.get("/api/operations/activity-centre", headers=ctx["trn_hdr"]).status_code == 403

        # Admin activity centre combines attendance correction + leave decision
        ra = client.get("/api/operations/activity-centre", headers=ctx["adm_hdr"])
        assert ra.status_code == 200
        assert ra.json()["total"] == 2

        filtered = client.get("/api/operations/activity-centre?search=Corrected", headers=ctx["adm_hdr"]).json()
        assert filtered["total"] == 1
        assert filtered["items"][0]["event_type"] == "attendance_correction"
        assert client.get("/api/operations/activity-centre?offset=1&limit=1", headers=ctx["adm_hdr"]).json()["total"] == 2

        # Scoped search: Trainer cannot see Bob Beta (b2); Learner gets empty
        st = client.get("/api/operations/search?q=Beta", headers=ctx["trn_hdr"]).json()
        assert st["learners"] == [] and st["batches"] == []
        sa = client.get("/api/operations/search?q=Beta", headers=ctx["adm_hdr"]).json()
        assert len(sa["learners"]) == 1 and len(sa["batches"]) == 1
        assert client.get("/api/operations/search?q=Alpha", headers=ctx["lrn_hdr"]).json() == {"learners": [], "batches": [], "trainers": []}

        # Notification sync deduplication
        s1 = client.post("/api/notifications/sync-alerts", headers=ctx["adm_hdr"])
        s2 = client.post("/api/notifications/sync-alerts", headers=ctx["adm_hdr"])
        assert s1.status_code == 200 and s2.status_code == 200
        assert s2.json()["created"] == 0
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()


def test_attendance_import_preview_dry_run(tmp_path):
    ctx = _setup(tmp_path)

    def override():
        s = ctx["Session"]()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)
        wb = Workbook()
        ws = wb.active
        ws.append(["learner_code", "batch_name", "attendance_date", "status", "remarks"])
        ws.append(["LRN-001", "Alpha", ctx["workday"].isoformat(), "Late", "Traffic"])
        ws.append(["LRN-999", "Alpha", ctx["workday"].isoformat(), "Present", ""])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        r = client.post(
            "/api/attendance/import-preview",
            headers=ctx["adm_hdr"],
            files={"file": ("preview.xlsx", buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["total_rows"] == 2
        assert data["valid_count"] == 1
        assert data["error_count"] == 1
        assert data["can_import"] is False
        assert data["preview"][0]["action"] == "Update"
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()


def test_tracker_coverage_and_assignment_boundary(tmp_path):
    from app.routers.operations import submission_tracker

    ctx = _setup(tmp_path)
    day = ctx["workday"]
    try:
        with ctx["Session"]() as db:
            trainer = db.query(User).filter_by(role="trainer").one()
            admin = db.query(User).filter_by(role="admin").one()
            alpha = db.query(Batch).filter_by(batch_name="Alpha").one()
            bob = db.query(Learner).filter_by(learner_code="LRN-002").one()
            db.query(LearnerBatch).filter_by(learner_id=bob.id).one().batch_id = alpha.id
            leave = db.query(LeaveApplication).one()
            leave.from_date = leave.to_date = day
            leave.learner_id = bob.id
            db.flush()
            row = submission_tracker(day, admin, db)["batches"][0]
            assert row["recorded_count"] == row["approved_leave_count"] == 1
            assert row["completion_percentage"] == 100 and row["missing_count"] == 0
            leave.learner_id = db.query(Attendance).one().learner_id
            db.flush()
            assert submission_tracker(day, trainer, db)["batches"][0]["missing_count"] == 1
            db.query(TrainerBatch).one().assigned_at = datetime.combine(day, datetime.min.time())
            db.flush()
            assert submission_tracker(day - timedelta(days=1), trainer, db)["batches"] == []
            assert submission_tracker(academy_today() + timedelta(days=1), admin, db)["batches"][0]["missing_count"] == 0
    finally:
        ctx["eng"].dispose()


def test_atomic_learner_preview_and_import(tmp_path):
    ctx = _setup(tmp_path)

    def override():
        with ctx["Session"]() as db:
            yield db

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)
        headers = "full_name,email,mobile,batch_name,joining_date,password"
        row = "New Student,new@example.com,9000000000,Alpha,2026-12-01,Synthetic123!"

        def upload(rows, path="import", role="adm"):
            data = chr(10).join([headers, *rows])
            return client.post(f"/api/learners/{path}", headers=ctx[role + "_hdr"],
                               files={"file": ("learners.csv", data, "text/csv")})

        assert upload([row], "import-preview", "trn").status_code == 403
        preview = upload([row], "import-preview")
        assert preview.json()["can_import"] and "Synthetic123!" not in preview.text
        invalid = upload([row, row, row.replace("2026-12-01", "bad")]).json()
        assert invalid["created"] == 0 and invalid["error_count"] == 2
        assert upload([row]).json()["created"] == 1
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()
