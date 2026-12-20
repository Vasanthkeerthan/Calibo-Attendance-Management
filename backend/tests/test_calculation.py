from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base
from app.models import Attendance, Batch, Holiday, LearnerBatch, LeaveApplication
from app.services.calculation import Period, dates, month_bounds
from app.services.common import academy_today
from calculation_checks import check_reports, populate


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "non_working_weekdays", frozenset({5, 6}))
    engine = create_engine(f"sqlite:///{tmp_path / 'calc.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_dashboard_reports_and_file_contents(engine, monkeypatch):
    check_reports(engine, monkeypatch)


FEB = month_bounds(2, 2021)
APR = month_bounds(4, 2021)


@pytest.fixture
def sample(engine):
    with Session(engine) as db:
        admin, _, batch, _, learner = populate(db)

        def period(bounds=FEB, **kwargs):
            db.flush()
            return Period(db, admin, *bounds, learner_id=learner.id, **kwargs)

        def mark(day, status="Present", bid=None):
            db.add(Attendance(learner_id=learner.id, batch_id=bid or batch.id, attendance_date=day,
                              marked_by=admin.id, status=status))

        def leave(first, last, status="Approved", kind="Full Day"):
            db.add(LeaveApplication(learner_id=learner.id, batch_id=batch.id, from_date=first,
                                    to_date=last, status=status, leave_type=kind, reason="Synthetic"))

        yield db, learner, period, mark, leave


def work(bounds):
    return [d for d in dates(*bounds) if d.weekday() < 5]


def test_brd_example(sample):
    _, _, period, mark, leave = sample
    days = work(APR)
    for day, status in zip(days, ["Present"]*16 + ["Late"]*2 + ["Absent"]*2):
        mark(day, status)
    leave(days[20], days[21])
    mark(days[20], "On Leave")
    result = period(APR).summary()
    assert [result[k] for k in ("total_working_days", "present_days", "late_days", "absent_days",
            "approved_leave_days", "countable_working_days", "attendance_percentage")] == [22,16,2,2,2,20,90]
    assert result["calculation_status"] == "complete"


@pytest.mark.parametrize("status,rate", [("Present", 100), ("Late", 100), ("Absent", 0)])
def test_uniform(sample, status, rate):
    _, _, period, mark, _ = sample
    for d in work(FEB):
        mark(d, status)
    assert period().summary()["attendance_percentage"] == rate


@pytest.mark.parametrize("joining,eligible", [(1,20), (15,10), (26,1), (28,0), (31,0)])
def test_joining(sample, joining, eligible):
    _, learner, period, mark, _ = sample
    learner.joining_date = date(2021, 2, joining) if joining <= 28 else date(2030, 1, 1)
    for d in work(FEB):
        mark(d)
    s = period(today=FEB[1]).summary()
    assert s["eligible_working_days"] == s["present_days"] == eligible
    assert s["attendance_percentage"] == (100 if eligible else None)


@pytest.mark.parametrize("status,kind,key,state", [
    ("Approved", "Full Day", "approved_leave_days", "unavailable"),
    ("Approved", "Half Day", "half_days", "unavailable"),
    ("Pending", "Full Day", "pending_days", "provisional"),
    ("Rejected", "Full Day", "missing_days", "provisional"),
    ("Cancelled", "Full Day", "missing_days", "provisional"),
])
def test_leave_resolution(sample, status, kind, key, state):
    _, _, period, _, leave = sample
    leave(*FEB, status, kind)
    s = period().summary()
    assert s[key] == 20 and s["absent_days"] == 0 and s["calculation_status"] == state
    assert s["approved_leave_days"] == (20 if key == "approved_leave_days" else 0)
    if state == "unavailable":
        assert s["attendance_percentage"] is None
        assert s["countable_working_days"] == (0 if kind == "Full Day" else None)


def test_future_approval_and_marks(sample):
    _, _, period, mark, leave = sample
    mark(FEB[0])
    mark(date(2021, 2, 2), "Absent")
    leave(date(2021, 2, 3), FEB[1])
    s = period(today=FEB[0]).summary()
    assert s["attendance_percentage"] == 100 and s["approved_leave_days"] == 0
    assert period(APR, today=FEB[0]).summary()["period"]["elapsed_through"] is None


def test_configured_weekends_and_holidays(sample, monkeypatch):
    db, learner, period, _, leave = sample
    learner.joining_date = date(2021, 2, 5)
    monkeypatch.setattr(get_settings(), "non_working_weekdays", frozenset({0}))
    for day in (2, 5):
        db.add(Holiday(holiday_date=date(2021, 2, day), title="Closed"))
    leave(*FEB)
    s = period(today=date(2021, 2, 8)).summary()
    assert s["approved_leave_days"] == 2 and s["non_working_days"] == 2
    assert s["excluded_days"] == 4


def test_transfer_return_and_closed_history(sample):
    db, learner, period, mark, leave = sample
    first = db.query(LearnerBatch).filter_by(learner_id=learner.id).one()
    first.end_date, first.is_active = date(2021, 2, 5), False
    second = Batch(batch_name="Other", batch_code="Other", course_name="Test", start_date=FEB[0], end_date=FEB[1])
    db.add(second)
    db.flush()
    db.add_all([LearnerBatch(learner_id=learner.id, batch_id=second.id, assigned_date=date(2021, 2, 8),
                             end_date=date(2021, 2, 12), is_active=False),
                LearnerBatch(learner_id=learner.id, batch_id=first.batch_id, assigned_date=date(2021, 2, 16),
                             end_date=date(2021, 2, 26), is_active=False)])
    learner.status = "Inactive"
    leave(date(2021, 2, 5), date(2021, 2, 10))
    mark(FEB[0])
    mark(date(2021, 2, 8), "Late", second.id)
    mark(date(2021, 2, 16))
    result = period()
    assert result.summary()["eligible_working_days"] == 19
    assert result.summary()["approved_leave_days"] == 1
    assert result.summary()["attended_days"] == 3
    assert period(batch_id=second.id).summary()["late_days"] == 1
    assert period(batch_id=first.batch_id).summary()["present_days"] == 2
    assert [r["eligible_working_days"] for r in result.rows()] == [14, 5]
    assert next(r for r in result.history if r["status"] == "Late")["batch_name"] == "Other"


def test_inactive_unknown_end_and_orphan_leave(sample):
    _, learner, period, mark, _ = sample
    mark(FEB[0], "On Leave")
    assert period().summary()["review_days"] == 1
    learner.status = "Inactive"
    s = period().summary()
    assert s["review_days"] == 20 and s["attendance_percentage"] is None


def test_cross_year_and_leap_month(sample):
    _, _, period, mark, leave = sample
    leave(date(2021, 12, 31), date(2022, 1, 3))
    for month, year in [(12, 2021), (1, 2022)]:
        assert period(month_bounds(month, year)).summary()["approved_leave_days"] == 1
    mark(date(2024, 2, 29))
    mark(date(2024, 3, 1))
    assert period(month_bounds(2, 2024)).summary()["present_days"] == 1


def test_business_date(monkeypatch):
    monkeypatch.setattr(get_settings(), "academy_timezone", "Asia/Kolkata")
    before = datetime(2025, 12, 31, 18, 29, 59, tzinfo=timezone.utc)
    after = before.replace(minute=30, second=0)
    assert academy_today(before) == date(2025, 12, 31)
    assert academy_today(after) == date(2026, 1, 1)
    monkeypatch.setattr(get_settings(), "academy_timezone", "UTC")
    assert academy_today(after) == date(2025, 12, 31)
