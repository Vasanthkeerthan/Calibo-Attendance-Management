"""Tests for Phase 1: Attendance Intelligence 2.0 endpoints, calculations, and RBAC."""
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import (
    Attendance,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    Trainer,
    TrainerBatch,
    User,
)
from app.security import hash_password, user_token
from app.services.common import academy_today


def _setup_fixture(tmp_path):
    eng = create_engine(
        f"sqlite:///{tmp_path / 'intel.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)
    db = Session()
    today = academy_today()
    pw = hash_password("SynthPass123!")

    admin = User(username="adm", email="adm@synth.test", password_hash=pw, role="admin", is_active=True)
    t1_u = User(username="trn1", email="trn1@synth.test", password_hash=pw, role="trainer", is_active=True)
    l1_u = User(username="lrn1", email="lrn1@synth.test", password_hash=pw, role="learner", is_active=True)
    l2_u = User(username="lrn2", email="lrn2@synth.test", password_hash=pw, role="learner", is_active=True)
    db.add_all([admin, t1_u, l1_u, l2_u])
    db.flush()

    b1 = Batch(batch_code="BAT-001", batch_name="Alpha", course_name="AI", start_date=today - timedelta(days=60), end_date=today + timedelta(days=60), status="Active")
    b2 = Batch(batch_code="BAT-002", batch_name="Beta", course_name="ML", start_date=today - timedelta(days=60), end_date=today + timedelta(days=60), status="Active")
    db.add_all([b1, b2])
    db.flush()

    t1 = Trainer(user_id=t1_u.id, trainer_code="TRN-001", full_name="Trainer One", mobile="9000000001", status="Active")
    db.add(t1)
    db.flush()
    db.add(TrainerBatch(trainer_id=t1.id, batch_id=b1.id, is_active=True, assigned_at=datetime(2020, 1, 1)))

    join_day = today - timedelta(days=20)
    l1 = Learner(user_id=l1_u.id, learner_code="LRN-001", full_name="Alice Learner", mobile="9000000011", joining_date=join_day, status="Active")
    l2 = Learner(user_id=l2_u.id, learner_code="LRN-002", full_name="Bob Learner", mobile="9000000012", joining_date=join_day, status="Active")
    db.add_all([l1, l2])
    db.flush()
    db.add(LearnerBatch(learner_id=l1.id, batch_id=b1.id, assigned_date=join_day, is_active=True))
    db.add(LearnerBatch(learner_id=l2.id, batch_id=b2.id, assigned_date=join_day, is_active=True))

    # Build deterministic working days for L1 (Alpha) and L2 (Beta)
    working = [today - timedelta(days=i) for i in range(20, -1, -1) if (today - timedelta(days=i)).weekday() != 6]
    # Add a holiday in the middle
    hol_day = working[4]
    db.add(Holiday(holiday_date=hol_day, title="Academy Holiday"))
    working = [d for d in working if d != hol_day]

    # L1: 3 consecutive absences, 3 late arrivals, rest Present (plus 1 approved leave day)
    leave_day = working[6]
    db.add(LeaveApplication(learner_id=l1.id, batch_id=b1.id, leave_type="Full Day", from_date=leave_day, to_date=leave_day, reason="Medical", status="Approved"))
    for idx, d in enumerate(working):
        if d == leave_day:
            db.add(Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=d, status="On Leave", marked_by=admin.id))
        elif idx in (1, 2, 3):
            db.add(Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=d, status="Absent", marked_by=admin.id))
        elif idx in (8, 9, 10):
            db.add(Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=d, status="Late", marked_by=admin.id))
        else:
            db.add(Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=d, status="Present", marked_by=admin.id))

    # L2 (Beta — outside trainer1 scope): all Present
    for d in working:
        db.add(Attendance(learner_id=l2.id, batch_id=b2.id, attendance_date=d, status="Present", marked_by=admin.id))

    db.commit()
    ctx = dict(
        eng=eng, Session=Session,
        admin_hdr={"Authorization": f"Bearer {user_token(admin)}"},
        t1_hdr={"Authorization": f"Bearer {user_token(t1_u)}"},
        l1_hdr={"Authorization": f"Bearer {user_token(l1_u)}"},
        l2_hdr={"Authorization": f"Bearer {user_token(l2_u)}"},
        b1_id=b1.id, b2_id=b2.id, l1_id=l1.id, l2_id=l2.id,
        leave_day=leave_day, hol_day=hol_day,
    )
    db.close()
    return ctx


def test_intelligence_risk_punctuality_batch_and_rbac(tmp_path):
    ctx = _setup_fixture(tmp_path)

    def override():
        s = ctx["Session"]()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)

        # Admin sees both batches and L1 flagged with explainable reasons
        r = client.get("/api/intelligence/risk-review", headers=ctx["admin_hdr"])
        assert r.status_code == 200
        data = r.json()
        assert data["advisory_only"] is True
        l1_entry = next(x for x in data["learners"] if x["learner_id"] == ctx["l1_id"])
        assert l1_entry["severity"] == "high"
        assert l1_entry["max_consecutive_absent"] == 3
        assert l1_entry["absent_days"] == 3
        assert l1_entry["late_days"] == 3
        assert any("consecutive" in msg.lower() for msg in l1_entry["reasons"])
        assert any("late" in msg.lower() for msg in l1_entry["reasons"])

        # Trainer sees ONLY assigned batch (b1) — never L2 or b2
        rt = client.get("/api/intelligence/risk-review", headers=ctx["t1_hdr"])
        assert rt.status_code == 200
        assert all(x["batch_id"] == ctx["b1_id"] for x in rt.json()["learners"])
        assert all(b["batch_id"] == ctx["b1_id"] for b in rt.json()["batches"])
        assert client.get(f"/api/intelligence/risk-review?batch_id={ctx['b2_id']}", headers=ctx["t1_hdr"]).status_code == 403

        # Learner denied staff intelligence routes
        for ep in ("/api/intelligence/risk-review", "/api/intelligence/punctuality", "/api/intelligence/batch-comparison"):
            assert client.get(ep, headers=ctx["l1_hdr"]).status_code == 403

        # Punctuality intelligence
        rp = client.get("/api/intelligence/punctuality", headers=ctx["admin_hdr"])
        assert rp.status_code == 200
        assert rp.json()["overview"]["total_late"] == 3
        assert "timestamp" in rp.json()["policy_notice"].lower()

        # Batch comparison
        rb = client.get("/api/intelligence/batch-comparison", headers=ctx["admin_hdr"])
        assert rb.status_code == 200
        assert len(rb.json()["batches"]) == 2
        b2_row = next(x for x in rb.json()["batches"] if x["batch_id"] == ctx["b2_id"])
        assert b2_row["attendance_percentage"] == 100.0

        # Trainer batch comparison scoped to b1 only
        rbt = client.get("/api/intelligence/batch-comparison", headers=ctx["t1_hdr"])
        assert rbt.status_code == 200
        assert [b["batch_id"] for b in rbt.json()["batches"]] == [ctx["b1_id"]]
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()


def test_heatmap_learner360_and_positive_commitment(tmp_path):
    ctx = _setup_fixture(tmp_path)

    def override():
        s = ctx["Session"]()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)

        # Learner heatmap: own OK, another learner 403
        rh = client.get("/api/intelligence/heatmap?days=30", headers=ctx["l1_hdr"])
        assert rh.status_code == 200
        assert rh.json()["scope"] == "learner"
        day_map = {d["date"]: d["status"] for d in rh.json()["days"]}
        assert day_map[ctx["hol_day"].isoformat()] == "Holiday"
        assert day_map[ctx["leave_day"].isoformat()] == "On Leave"
        assert client.get(f"/api/intelligence/heatmap?learner_id={ctx['l2_id']}", headers=ctx["l1_hdr"]).status_code == 403

        # Learner 360: Admin OK, Trainer OK for L1, 403 for L2; Learner OK for self, 403 for L2
        r360_adm = client.get(f"/api/intelligence/learner-360/{ctx['l1_id']}", headers=ctx["admin_hdr"])
        assert r360_adm.status_code == 200
        assert r360_adm.json()["attention"]["needs_review"] is True
        assert client.get(f"/api/intelligence/learner-360/{ctx['l1_id']}", headers=ctx["t1_hdr"]).status_code == 200
        assert client.get(f"/api/intelligence/learner-360/{ctx['l2_id']}", headers=ctx["t1_hdr"]).status_code == 403
        r360_self = client.get(f"/api/intelligence/learner-360/{ctx['l1_id']}", headers=ctx["l1_hdr"])
        assert r360_self.status_code == 200
        assert r360_self.json()["attention"] is None  # No shaming indicators exposed to learners
        assert client.get(f"/api/intelligence/learner-360/{ctx['l2_id']}", headers=ctx["l1_hdr"]).status_code == 403

        # Commitment: positive streak does NOT break on approved leave or holiday; NO bunk/skip fields
        rc = client.get("/api/intelligence/commitment", headers=ctx["l2_hdr"])
        assert rc.status_code == 200
        cdata = rc.json()
        assert cdata["summary"]["attendance_percentage"] == 100.0
        assert cdata["streak"]["current_streak"] >= 10
        raw_text = str(cdata).lower()
        assert "skip" not in raw_text and "bunk" not in raw_text and "permissible absence" not in raw_text
        assert client.get("/api/intelligence/commitment", headers=ctx["admin_hdr"]).status_code == 403
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()

