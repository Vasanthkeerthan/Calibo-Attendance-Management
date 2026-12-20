"""Synthetic HTTP reconciliation shared by the SQLite and isolated MySQL suites."""
import csv
from datetime import date, datetime
from io import BytesIO, StringIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models import (Attendance, AttendanceAuditLog, Batch, Learner, LearnerBatch,
                        LeaveApplication, Trainer, TrainerBatch, User)
from app.security import user_token
from app.services.calculation import dates


def populate(db):
    def user(name, role):
        u = User(username=name, email=name+"@example.test", role=role, password_hash="disabled")
        db.add(u)
        db.flush()
        return u

    admin = user("calc_admin", "admin")
    staff = user("calc_staff", "trainer")
    trainer = Trainer(user_id=staff.id, trainer_code="calcT", full_name="Trainer", mobile="000")
    batch = Batch(batch_code="calcB", batch_name="Calculation", course_name="Test",
                  start_date=date(2020, 1, 1), end_date=date(2035, 12, 31))
    db.add_all([trainer, batch])
    db.flush()
    db.add(TrainerBatch(trainer_id=trainer.id, batch_id=batch.id, assigned_at=datetime(2020, 1, 1)))
    learners = []
    for name, day in [("calc_mid", 15), ("calc_full", 1)]:
        account = user(name, "learner")
        learner = Learner(user_id=account.id, learner_code=name, full_name=name, mobile="000",
                          joining_date=date(2021, 2, day))
        db.add(learner)
        db.flush()
        db.add(LearnerBatch(learner_id=learner.id, batch_id=batch.id, assigned_date=date(2021, 2, 1)))
        learners.append(learner)
    db.flush()
    return admin, staff, batch, *learners


def check_reports(engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "non_working_weekdays", frozenset({5, 6}))
    with Session(engine, expire_on_commit=False) as db:
        admin, trainer, batch, mid, full = populate(db)
        for learner, status in [(mid, "Present"), (full, "Absent")]:
            for day in dates(learner.joining_date, date(2021, 2, 28)):
                if day.weekday() < 5:
                    db.add(Attendance(learner_id=learner.id, batch_id=batch.id, attendance_date=day,
                                      status=status, marked_by=admin.id))
        db.commit()
        personal = mid.user

    def session():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    with TestClient(app) as client:
        def get(path, args, role=admin, expected=200):
            response = client.get("/api/" + path, params=args,
                                  headers={"Authorization": "Bearer " + user_token(role)})
            assert response.status_code == expected, (path, response.status_code)
            return response

        month = dict(month=2, year=2021)
        selected = dict(**month, batch_id=batch.id)
        monthly = get("reports/monthly", selected).json()
        pooled = monthly["summary"]
        assert pooled["attendance_percentage"] == 33.33 and pooled["calculation_status"] == "provisional"
        assert pooled["countable_working_days"] == 30 and pooled["absent_days"] == 20
        for role in [admin, trainer]:
            assert get(role.role+"/dashboard", selected, role).json()["summary"] == pooled
            assert get("reports/monthly", selected, role).json() == monthly
            assert get("reports/batch-summary", selected, role).json()["summary"] == pooled
        own = get("reports/individual", month, personal).json()["summary"]
        assert own["attendance_percentage"] == 100 and own["eligible_working_days"] == 10
        assert get("attendance/my-calendar", month, personal).json()["summary"] == own
        overall = get("reports/individual", {}, personal).json()["summary"]
        dashboard = get("learner/dashboard", {}, personal).json()["summary"]
        assert all(dashboard[k] == v for k, v in overall.items())
        get("reports/individual", dict(learner_id=full.id), personal, 403)
        get("reports/monthly", selected, personal, 403)
        get("reports/export", dict(report_type="monthly", **selected), personal, 403)
        get("reports/monthly", dict(selected, month=13), admin, 422)
        get("reports/monthly", dict(selected, batch_id=batch.id+10000), trainer, 403)

        for mode, params, count in [
            ("daily", dict(batch_id=batch.id, report_date="2021-02-15"), 2),
            ("weekly", dict(batch_id=batch.id, start_date="2021-02-15"), 2),
            ("monthly", selected, 2), ("batch", selected, 1),
            ("individual", dict(**month, learner_id=mid.id), 10),
        ]:
            path = "reports/" + ("batch-summary" if mode == "batch" else mode)
            result = get(path, params, trainer).json()
            rows = result.get("rows", result.get("attendance_history"))
            assert len(rows) == count
            if mode in ("daily", "weekly"):
                assert result["summary"]["attendance_percentage"] == 50
            for fmt in ("csv", "xlsx"):
                raw = get("reports/export", dict(report_type=mode, format=fmt, **params), trainer)
                if fmt == "csv":
                    actual = list(csv.DictReader(StringIO(raw.text)))
                else:
                    sheet = load_workbook(BytesIO(raw.content)).active.values
                    headers = next(sheet)
                    actual = [dict(zip(headers, row)) for row in sheet]
                assert len(actual) == count
                for row, item in zip(rows, actual):
                    summary = result["summary"] if mode == "individual" else row
                    for heading, key in [("Attendance %", "attendance_percentage"), ("Late", "late_days"),
                                         ("Present", "present_days"), ("Absent", "absent_days"),
                                         ("Countable Days", "countable_working_days"),
                                         ("Approved Leave", "approved_leave_days")]:
                        assert float(item[heading]) == summary[key]
                    assert item["Calculation"] == summary["calculation_status"]
                    assert item["From"] == summary["period"]["start"]
                    if mode in ("individual", "daily"):
                        assert item["Status"] == row["status"]
                    if mode == "individual":
                        assert item["Date"] == row["date"]
        filtered = get("reports/export", dict(**selected, report_type="monthly", format="csv", search="calc_mid"))
        assert [row["Learner ID"] for row in csv.DictReader(StringIO(filtered.text))] == ["calc_mid"]

        with Session(engine) as db:
            key = db.query(Attendance).filter_by(learner_id=mid.id, attendance_date=mid.joining_date).one().id
        correction = dict(status="Absent", reason="Synthetic correction")
        for actor, expected in [(trainer, 403), (admin, 200), (admin, 200)]:
            response = client.put(f"/api/attendance/{key}", json=correction,
                                  headers={"Authorization": "Bearer " + user_token(actor)})
            assert response.status_code == expected
        revised = get("reports/monthly", selected).json()["summary"]
        assert revised["attendance_percentage"] == 30
        assert get("admin/dashboard", selected).json()["summary"] == revised
        assert get("attendance/my-calendar", month, personal).json()["summary"]["attendance_percentage"] == 90
        with Session(engine) as db:
            assert db.query(AttendanceAuditLog).filter_by(attendance_id=key, changed_by=admin.id).count() == 1
            db.add(LeaveApplication(learner_id=mid.id, batch_id=batch.id, leave_type="Half Day",
                                    reason="Synthetic", status="Approved", from_date=mid.joining_date,
                                    to_date=mid.joining_date))
            db.commit()
        for fmt in ("xlsx", "csv"):
            response = get("reports/export", dict(**selected, report_type="monthly", format=fmt, search="calc_mid"))
            if fmt == "xlsx":
                values = load_workbook(BytesIO(response.content)).active.values
                item = dict(zip(next(values), next(values)))
            else:
                item = next(csv.DictReader(StringIO(response.text)))
            assert not item["Attendance %"] and item["Calculation"] == "unavailable"
            assert int(item["Half Day"]) == 1

        for day, code in [("2021-02-12", 403), ("2021-02-20", 409), ("2021-02-15", 409)]:
            raw = f"learner_code,batch_name,attendance_date,status\ncalc_mid,Calculation,{day},Present"
            response = client.post("/api/attendance/import", files={"file": ("fixture.csv", raw)},
                                   headers={"Authorization": "Bearer " + user_token(admin)})
            assert response.status_code == code
