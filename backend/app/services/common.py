from datetime import date, datetime, timedelta, timezone
from typing import Protocol, Sequence
from sqlalchemy.orm import Session

from app.models import (
    Holiday,
    LearnerBatch,
    Notification,
    SystemSetting,
    TrainerBatch,
)

DEFAULT_SETTINGS = {
    "trainer_can_approve_leave": ("true", "Allow trainers to approve or reject leave applications for assigned batches"),
    "trainer_correction_window_days": ("3", "Number of days within which trainers can correct submitted attendance"),
    "allow_past_date_leave": ("false", "Allow learners to apply for leave on past dates"),
    "allow_multiple_trainers_per_batch": ("true", "Allow assigning multiple trainers to a single batch"),
}


def ensure_default_settings(db: Session) -> dict[str, str]:
    """Ensure system_settings has defaults and return key-value map."""
    existing = {row.setting_key: row for row in db.query(SystemSetting).all()}
    changed = False
    for key, (val, desc) in DEFAULT_SETTINGS.items():
        if key not in existing:
            db.add(SystemSetting(setting_key=key, setting_value=val, description=desc))
            changed = True
    if changed:
        db.flush()
        existing = {row.setting_key: row for row in db.query(SystemSetting).all()}
    return {k: v.setting_value for k, v in existing.items()}


def read_settings(db: Session) -> dict[str, str]:
    values = {k: v[0] for k, v in DEFAULT_SETTINGS.items()}
    values.update(db.query(SystemSetting.setting_key, SystemSetting.setting_value).all())
    return values


def get_bool_setting(db: Session, key: str, default: bool = False) -> bool:
    settings_map = read_settings(db)
    val = settings_map.get(key)
    if val is None:
        return default
    return val.lower() in {"true", "1", "yes"}


def get_int_setting(db: Session, key: str, default: int = 0) -> int:
    settings_map = read_settings(db)
    val = settings_map.get(key)
    try:
        return int(val) if val is not None else default
    except ValueError:
        return default


def generate_code(db: Session, model, column_name: str, prefix: str) -> str:
    """Generate sequential human-readable IDs like BAT-001, TRN-001, LRN-001."""
    count = db.query(model).count() + 1
    while True:
        candidate = f"{prefix}-{count:03d}"
        exists = db.query(model).filter(getattr(model, column_name) == candidate).first()
        if not exists:
            return candidate
        count += 1


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    notif_type: str,
    reference_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=notif_type,
        reference_id=reference_id,
    )
    db.add(notif)
    return notif


def get_holiday_dates(db: Session, start_date: date, end_date: date) -> set[date]:
    rows = (
        db.query(Holiday.holiday_date)
        .filter(Holiday.holiday_date >= start_date, Holiday.holiday_date <= end_date)
        .all()
    )
    return {r[0] for r in rows}


def is_non_working_day(day: date, holiday_dates: set[date]) -> bool:
    """Sunday (weekday 6) or explicit academy holiday is a non-working day."""
    return day.weekday() == 6 or day in holiday_dates


def iter_working_days(start_date: date, end_date: date, holiday_dates: set[date]) -> list[date]:
    days: list[date] = []
    cur = start_date
    while cur <= end_date:
        if not is_non_working_day(cur, holiday_dates):
            days.append(cur)
        cur += timedelta(days=1)
    return days


class AttendanceStatus(Protocol):
    @property
    def status(self) -> str: ...


def compute_attendance_summary(
    records: Sequence[AttendanceStatus],
    total_working_days: int,
) -> dict:
    """
    Compute attendance summary using the exact BRD Section 5.6 formula:
    Attendance % = ((Present + Late) / (Total Working Days - Approved Leave Days)) * 100
    """
    present = sum(1 for r in records if r.status == "Present")
    late = sum(1 for r in records if r.status == "Late")
    absent = sum(1 for r in records if r.status == "Absent")
    on_leave = sum(1 for r in records if r.status == "On Leave")

    effective_working_days = max(total_working_days, present + late + absent + on_leave)
    countable_working_days = max(0, effective_working_days - on_leave)
    attended = present + late

    if countable_working_days == 0:
        percentage = 100.0 if attended > 0 else 0.0
    else:
        percentage = round((attended / countable_working_days) * 100, 2)

    return {
        "total_working_days": effective_working_days,
        "countable_working_days": countable_working_days,
        "present_days": present,
        "late_days": late,
        "absent_days": absent,
        "approved_leave_days": on_leave,
        "attendance_percentage": percentage,
    }


def get_trainer_batch_ids(db: Session, trainer_id: int) -> list[int]:
    rows = (
        db.query(TrainerBatch.batch_id)
        .filter(TrainerBatch.trainer_id == trainer_id, TrainerBatch.is_active.is_(True),
                TrainerBatch.assigned_at <= datetime.now(timezone.utc).replace(tzinfo=None))
        .all()
    )
    return [r[0] for r in rows]


def get_learner_active_assignment(db: Session, learner_id: int) -> LearnerBatch | None:
    return (
        db.query(LearnerBatch)
        .filter(LearnerBatch.learner_id == learner_id, LearnerBatch.is_active.is_(True))
        .first()
    )
