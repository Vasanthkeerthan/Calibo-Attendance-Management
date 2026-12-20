"""Only the isolated SQLite fixture and a private in-memory delivery callback."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from secrets import token_urlsafe

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from app.config import Settings
from app.database import get_db
from app.main import app
from app.models import (Attendance, AttendanceAuditLog, Learner, LearnerBatch, LeaveApplication,
                        Notification, TrainerBatch, User)
from app.routers import auth
from app.security import create_access_token, hash_password, session_stamp, verify_password
from test_attendance_system import client, _login


@pytest.fixture
def db(client):
    yield from app.dependency_overrides[get_db]()


@pytest.fixture
def identities(db, client):
    password = token_urlsafe()
    digest = hash_password(password)
    users = db.query(User).all()
    for user in users:
        user.password_hash = digest
    db.commit()
    return {u.username: _login(client, u.username, password) for u in users}


def test_login_and_session_lifetime(client, db):
    user = db.get(User, 1)
    password = token_urlsafe()
    user.password_hash = hash_password(password)
    db.commit()
    headers = _login(client, user.email, password)
    def me(h):
        return client.get("/api/auth/me", headers=h).status_code
    assert me(headers) == 200
    assert me({}) == me({"Authorization": "Bearer malformed"}) == 401
    expired = create_access_token(dict(user_id=user.id, role=user.role,
                                       stamp=session_stamp(user.password_hash)), -1)
    assert me({"Authorization": "Bearer " + expired}) == 401
    assert me({"Authorization": "Bearer " + create_access_token({"user_id": 1})}) == 401
    def failed(name, value):
        response = client.post("/api/auth/login", json=dict(identifier=name, password=value))
        assert response.status_code == 401
        return response.json()
    wrong = failed(user.username, token_urlsafe())
    assert wrong == failed("unknown", password)
    user.is_active = False
    db.commit()
    assert me(headers) == 401
    assert wrong == failed(user.email, password)


def test_password_change_revokes_old_sessions(client, db):
    user = db.get(User, 1)
    password = token_urlsafe()
    user.password_hash = hash_password(password)
    user.reset_token = token_urlsafe()
    db.commit()
    headers = _login(client, user.username, password)
    result = client.post("/api/auth/change-password", headers=headers,
                         json=dict(current_password=password, new_password=token_urlsafe()))
    assert result.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    fresh = {"Authorization": "Bearer " + result.json()["access_token"]}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200
    db.refresh(user)
    assert user.reset_token is None


def test_public_recovery_disabled_and_limited(client, db, monkeypatch):
    monkeypatch.setattr(auth, "monotonic", lambda: 100)
    user = db.get(User, 1)
    def request(email):
        return client.post("/api/auth/forgot-password", json={"email": email})
    known = request(user.email)
    unknown = request("missing@example.com")
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json() and set(known.json()) == {"message"}
    db.refresh(user)
    assert user.reset_token is None
    assert client.post("/api/auth/reset-password", json=dict(token=token_urlsafe(),
                       new_password=token_urlsafe())).status_code == 403
    for _ in range(3):
        assert request(user.email).status_code == 200
    assert request(user.email).status_code == 429
    secret = token_urlsafe()
    error = client.post("/api/auth/reset-password", json={"token": secret})
    assert error.status_code == 422 and secret not in error.text


def test_private_reset_lifecycle(client, identities, db, caplog):
    inbox = []
    app.dependency_overrides[auth.recovery_delivery] = lambda: lambda email, token: inbox.append(token)
    user = db.get(User, 1)
    password = token_urlsafe()
    def issue():
        response = client.post("/api/auth/forgot-password", json={"email": user.email})
        assert response.status_code == 200
        token = inbox[-1]
        assert token not in response.text
        db.refresh(user)
        assert user.reset_token == sha256(token.encode()).hexdigest()
        return token
    def reset(token):
        return client.post("/api/auth/reset-password", json=dict(token=token, new_password=password)).status_code
    expired = issue()
    old_hash = user.password_hash
    user.reset_token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
    db.commit()
    assert reset(expired) == 400
    token = issue()
    assert reset(token_urlsafe()) == 400
    db.refresh(user)
    assert user.password_hash == old_hash
    assert reset(token) == 200
    assert reset(token) == 400
    db.refresh(user)
    assert not user.reset_token and not user.reset_token_expires_at
    assert verify_password(password, user.password_hash)
    assert client.get("/api/auth/me", headers=identities["admin"]).status_code == 401
    assert all(t not in caplog.text for t in inbox)


def test_production_config(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY")
    cfg = dict(_env_file=None, app_env="production",
               database_url="mysql+pymysql://academy:" + token_urlsafe() + "@localhost/fixture")
    with pytest.raises(ValidationError):
        Settings(**cfg)
    cfg["jwt_secret_key"] = token_urlsafe(48)
    assert Settings(**cfg).jwt_algorithm == "HS256"
    for bad in (dict(jwt_secret_key="a" * 48), dict(cors_origins="*"),
                dict(database_url="sqlite://"), dict(jwt_algorithm="none"),
                dict(access_token_expire_minutes=721)):
        with pytest.raises(ValidationError):
            Settings(**(cfg | bad))


def test_all_protected_routes_require_authentication(client):
    public = {"/", "/api/health", "/api/auth/login", "/api/auth/forgot-password",
              "/api/auth/reset-password"}
    for path, operations in app.openapi()["paths"].items():
        if path in public:
            continue
        for method, operation in operations.items():
            assert operation.get("security"), path
            for param in operation.get("parameters", []):
                if param["in"] == "path":
                    path = path.replace("{" + param["name"] + "}", "1")
            assert client.request(method, path).status_code == 401, path


def test_scoped_history_and_exports(client, identities, db):
    today = date.today()
    db.add(LearnerBatch(learner_id=1, batch_id=2, assigned_date=today - timedelta(days=40),
                        end_date=today - timedelta(days=21), is_active=False))
    for batch, label in ((1, "visible"), (2, "private")):
        db.add(Attendance(learner_id=1, batch_id=batch, attendance_date=today, status="Present",
                          marked_by=1, remarks=label))
        db.add(LeaveApplication(learner_id=1, batch_id=batch, from_date=today, to_date=today, reason=label))
    db.commit()
    def get(role, path):
        return client.get("/api/" + path, headers=identities[role])
    history = "learners/1/batch-history"
    report = f"reports/individual?learner_id=1&month={today.month}&year={today.year}"
    assert len(get("admin", history).json()) == 2
    assert [row["batch_id"] for row in get("trainer1", history).json()] == [1]
    assert "private" in get("admin", report).text
    assert "private" in get("learner1", report).text
    assert get("trainer1", report + "&batch_id=2").status_code == 403
    assert "private" not in get("trainer1", report).text
    assert "visible" in get("trainer1", report).text
    for path in (history, report, "batches/1/learners", "reports/monthly?batch_id=1&month=1&year=2026",
                 "learners?batch_id=1&offset=0", "attendance/history?batch_id=1&page=2"):
        assert get("trainer2", path).status_code == 403
    for fmt in ("xlsx", "csv"):
        path = f"reports/export?report_type=individual&learner_id=1&format={fmt}"
        assert get("trainer2", path).status_code == 403
        assert get("learner1", path).status_code == 403
        response = get("trainer1", path)
        assert response.status_code == 200
        content = (str(list(load_workbook(BytesIO(response.content)).active.values))
                   if fmt == "xlsx" else response.text)
        assert "visible" in content and "private" not in content
        assert get("trainer1", path + "&batch_id=2").status_code == 403
    db.query(TrainerBatch).filter_by(trainer_id=1).update({"is_active": False})
    db.commit()
    for path in (history, report, "reports/export?report_type=individual&learner_id=1"):
        assert get("trainer1", path).status_code == 403
    assert get("trainer1", "leaves").json() == []


def test_foreign_objects_and_denied_writes(client, identities, db):
    today = date.today()
    user = User(username="other", email="other@example.com", role="learner",
                password_hash=hash_password(token_urlsafe()))
    db.add(user)
    db.flush()
    db.add(Learner(user_id=user.id, learner_code="OTHER", full_name="Other", mobile="0000000000",
                   joining_date=today))
    db.flush()
    db.add(LeaveApplication(learner_id=2, batch_id=2, from_date=today, to_date=today, reason="private"))
    db.add(Attendance(learner_id=2, batch_id=2, attendance_date=today, status="Present", marked_by=1))
    db.add(Notification(user_id=user.id, title="Private", message="Private", type="leave_submitted"))
    db.commit()
    for role in ("trainer1", "learner1"):
        h = identities[role]
        assert client.get("/api/reports/individual?learner_id=2", headers=h).status_code == 403
        assert client.get("/api/leaves/1", headers=h).status_code == 404
        assert client.get("/api/leaves/1/attachment", headers=h).status_code == 404
        assert client.post("/api/leaves/1/decision", headers=h,
                           json={"action": "Approved"}).status_code in (403, 404)
        assert client.put("/api/attendance/1", headers=h, json={"status": "Absent",
                          "reason": "Correction"}).status_code in (403, 404)
        assert client.post("/api/notifications/1/read", headers=h).status_code == 404
    db.expire_all()
    assert db.get(Attendance, 1).status == "Present"
    assert db.get(LeaveApplication, 1).status == "Pending"
    assert not db.get(Notification, 1).is_read
    assert not db.query(AttendanceAuditLog).count()


def test_import_validates_every_row_before_write(client, identities, db):
    header = "learner_code,batch_name,attendance_date,status,remarks\n"
    def row(code="LRN-001", batch="DIET Path-1 Batch-1", days=int(date.today().weekday() == 6)):
        return f"{code},{batch},{date.today() - timedelta(days=days)},Present,check\n"
    def send(role, data):
        return client.post("/api/attendance/import", headers=identities[role],
                           files={"file": ("input.csv", header + data, "text/csv")})
    for role in ("learner1", "trainer2"):
        assert send(role, row()).status_code == 403
    for invalid in (row(batch="AI Academy Batch-1"), row("unknown"), row(batch="wrong"), row(days=50)):
        result = send("trainer1", row() + invalid)
        assert result.status_code == 403
        assert result.json()["detail"] == "Row 3: unavailable learner or batch"
    assert db.query(Attendance).count() == db.query(AttendanceAuditLog).count() == 0
    ambiguous = header.replace("remarks", "learner_code") + row()
    assert client.post("/api/attendance/import", headers=identities["trainer1"],
                       files={"file": ("input.csv", ambiguous)}).status_code == 422
    assert send("trainer1", row()).status_code == 200
    assert db.query(Attendance).count() == 1


def test_assignment_start_limits_history(client, identities, db):
    day = date.today() - timedelta(days=4)
    db.query(TrainerBatch).filter_by(trainer_id=1).update(
        {"assigned_at": datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)})
    db.add(Attendance(learner_id=1, batch_id=1, attendance_date=day, status="Present",
                      marked_by=1, remarks="earlier"))
    db.add(LeaveApplication(learner_id=1, batch_id=1, from_date=day, to_date=day, reason="earlier"))
    db.commit()
    h = identities["trainer1"]
    for endpoint in ("attendance/history", "leaves", "reports/individual?learner_id=1",
                     "reports/export?report_type=individual&learner_id=1&format=csv"):
        response = client.get("/api/" + endpoint, headers=h)
        assert response.status_code == 200 and "earlier" not in response.text
    assert client.get(f"/api/reports/daily?report_date={day}&batch_id=1", headers=h).status_code == 403
    assert client.get(f"/api/attendance/sheet?attendance_date={day}&batch_id=1", headers=h).status_code == 403
    data = f"learner_code,batch_name,attendance_date,status\nLRN-001,DIET Path-1 Batch-1,{day},Absent"
    assert client.post("/api/attendance/import", files={"file": ("input.csv", data)}, headers=h).status_code == 403
    db.expire_all()
    assert db.get(Attendance, 1).status == "Present"
