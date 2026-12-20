from zoneinfo import ZoneInfo
from datetime import date, datetime, timedelta, timezone
from app.config import get_settings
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


def create_unique_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    notif_type: str,
    reference_id: int | None = None,
) -> Notification | None:
    """Insert notification only if an identical unread notification does not already exist."""
    existing = (
        db.query(Notification.id)
        .filter(
            Notification.user_id == user_id,
            Notification.type == notif_type,
            Notification.reference_id == reference_id,
            Notification.title == title,
            Notification.is_read.is_(False),
        )
        .first()
    )
    if existing:
        return None
    return create_notification(db, user_id, title, message, notif_type, reference_id)


def get_holiday_dates(db: Session, start_date: date, end_date: date) -> set[date]:
    rows = (
        db.query(Holiday.holiday_date)
        .filter(Holiday.holiday_date >= start_date, Holiday.holiday_date <= end_date)
        .all()
    )
    return {r[0] for r in rows}


def academy_today(now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    zone = ZoneInfo(get_settings().academy_timezone)
    return now.astimezone(zone).date()


def is_non_working_day(day: date, holiday_dates) -> bool:
    return day.weekday() in get_settings().non_working_weekdays or day in holiday_dates


class AttendanceStatus(Protocol):
    @property
    def status(self) -> str: ...


def compute_attendance_summary(
    records: Sequence[AttendanceStatus],
    total_working_days: int,
) -> dict:
    """Compatibility for already resolved, eligible daily records only."""
    from collections import Counter
    from app.services.calculation import summarize
    if len(records) > total_working_days:
        raise ValueError("Records exceed eligible days")
    counts = Counter(r.status for r in records)
    counts["Unmarked"] += total_working_days - len(records)
    return summarize(counts)


def trainer_starts(db: Session, trainer_id: int) -> dict[int, date]:
    rows = (
        db.query(TrainerBatch.batch_id, TrainerBatch.assigned_at)
        .filter(TrainerBatch.trainer_id == trainer_id, TrainerBatch.is_active.is_(True),
                TrainerBatch.assigned_at <= datetime.now(timezone.utc).replace(tzinfo=None))
        .all()
    )
    return {bid: timestamp.date() for bid, timestamp in rows}


def get_trainer_batch_ids(db: Session, trainer_id: int) -> list[int]:
    return list(trainer_starts(db, trainer_id))


def get_learner_active_assignment(db: Session, learner_id: int) -> LearnerBatch | None:
    return (
        db.query(LearnerBatch)
        .filter(LearnerBatch.learner_id == learner_id, LearnerBatch.is_active.is_(True))
        .first()
    )
