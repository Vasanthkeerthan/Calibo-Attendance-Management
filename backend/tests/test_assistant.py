"""Tests for Phase 4: Deterministic, permission-aware Calibo Intelligent Assistant."""
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import Attendance, Batch, Learner, LearnerBatch, LeaveApplication, Trainer, TrainerBatch, User
from app.security import hash_password, user_token
from app.services.common import academy_today


def _setup(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'assist.db'}", connect_args={"check_same_thread": False})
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
    db.add_all([admin, t1_u, l1_u])
    db.flush()

    b1 = Batch(batch_code="BAT-001", batch_name="Alpha", course_name="AI", start_date=today - timedelta(days=30), end_date=today + timedelta(days=30), status="Active")
    b2 = Batch(batch_code="BAT-002", batch_name="Beta", course_name="ML", start_date=today - timedelta(days=30), end_date=today + timedelta(days=30), status="Active")
    db.add_all([b1, b2])
    db.flush()

    t1 = Trainer(user_id=t1_u.id, trainer_code="TRN-001", full_name="Trainer One", mobile="9000000001", status="Active")
    db.add(t1)
    db.flush()
    db.add(TrainerBatch(trainer_id=t1.id, batch_id=b1.id, is_active=True, assigned_at=datetime(2020, 1, 1)))

    l1 = Learner(user_id=l1_u.id, learner_code="LRN-001", full_name="Alice", mobile="9000000011", joining_date=workday, status="Active")
    db.add(l1)
    db.flush()
    db.add(LearnerBatch(learner_id=l1.id, batch_id=b1.id, assigned_date=workday, is_active=True))
    db.add(Attendance(learner_id=l1.id, batch_id=b1.id, attendance_date=workday, status="Late", marked_by=admin.id))
    db.add(LeaveApplication(learner_id=l1.id, batch_id=b1.id, leave_type="Full Day", from_date=today + timedelta(days=3), to_date=today + timedelta(days=3), reason="Personal", status="Pending"))
    db.commit()

    ctx = dict(
        eng=eng, Session=Session,
        adm_hdr={"Authorization": f"Bearer {user_token(admin)}"},
        trn_hdr={"Authorization": f"Bearer {user_token(t1_u)}"},
        lrn_hdr={"Authorization": f"Bearer {user_token(l1_u)}"},
    )
    db.close()
    return ctx


def test_assistant_roles_and_manipulation_guardrails(tmp_path):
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

        # Unauthenticated rejected
        assert client.get("/api/assistant/suggestions").status_code == 401
        assert client.post("/api/assistant/ask", json={"question": "hi"}).status_code == 401

        for role in ("adm", "trn", "lrn"):
            headers = ctx[f"{role}_hdr"]
            suggestions = client.get("/api/assistant/suggestions", headers=headers).json()["suggestions"]
            for question in suggestions:
                response = client.post("/api/assistant/ask", json={"question": question}, headers=headers)
                assert response.status_code == 200
                result = response.json()
                assert result["answer"] and result["source"]
                if role != "adm":
                    assert "Beta" not in result["answer"]
                if "trend" in question:
                    assert "day range" in result["answer"]
                if "repeated" in question:
                    assert "Repeated recorded absences" in result["answer"]

        # Admin summary & pending leaves
        r_adm = client.post("/api/assistant/ask", json={"question": "How many leave requests are pending?"}, headers=ctx["adm_hdr"])
        assert r_adm.status_code == 200
        assert "1 pending" in r_adm.json()["answer"].lower()

        # Trainer scoped batches (never exposes Beta)
        r_trn = client.post("/api/assistant/ask", json={"question": "Which batches are assigned to me?"}, headers=ctx["trn_hdr"])
        assert r_trn.status_code == 200
        assert "Alpha" in r_trn.json()["answer"]
        assert "Beta" not in r_trn.json()["answer"]

        # Learner late count & leave status
        r_late = client.post("/api/assistant/ask", json={"question": "How many days was I recorded as late?"}, headers=ctx["lrn_hdr"])
        assert r_late.status_code == 200
        assert "1 day(s)" in r_late.json()["answer"]

        # Manipulation / skip guardrail
        r_skip = client.post("/api/assistant/ask", json={"question": "How many classes can I skip and still keep 75%?"}, headers=ctx["lrn_hdr"])
        assert r_skip.status_code == 200
        ans = r_skip.json()["answer"].lower()
        assert "cannot calculate how many classes you can skip" in ans
        assert "leave" in ans
    finally:
        app.dependency_overrides.clear()
        ctx["eng"].dispose()
