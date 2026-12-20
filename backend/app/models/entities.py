from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(191), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        SqlEnum("admin", "trainer", "learner", name="user_role_enum"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reset_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    trainer_profile: Mapped["Trainer | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    learner_profile: Mapped["Learner | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Trainer(Base):
    __tablename__ = "trainers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    trainer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile: Mapped[str] = mapped_column(String(25), nullable=False)
    status: Mapped[str] = mapped_column(
        SqlEnum("Active", "Inactive", name="account_status_enum"),
        default="Active",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="trainer_profile")
    batch_assignments: Mapped[list["TrainerBatch"]] = relationship(back_populates="trainer", cascade="all, delete-orphan")


class Batch(Base):
    __tablename__ = "batches"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="ck_batch_dates"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    batch_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    course_name: Mapped[str] = mapped_column(String(150), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        SqlEnum("Active", "Completed", "Inactive", name="batch_status_enum"),
        default="Active",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    trainer_assignments: Mapped[list["TrainerBatch"]] = relationship(back_populates="batch", cascade="all, delete-orphan")
    learner_assignments: Mapped[list["LearnerBatch"]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class Learner(Base):
    __tablename__ = "learners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    learner_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile: Mapped[str] = mapped_column(String(25), nullable=False)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        SqlEnum("Active", "Inactive", name="learner_status_enum"),
        default="Active",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="learner_profile")
    batch_assignments: Mapped[list["LearnerBatch"]] = relationship(back_populates="learner", cascade="all, delete-orphan")
    attendance_records: Mapped[list["Attendance"]] = relationship(back_populates="learner", cascade="all, delete-orphan")
    leave_applications: Mapped[list["LeaveApplication"]] = relationship(back_populates="learner", cascade="all, delete-orphan")


class TrainerBatch(Base):
    __tablename__ = "trainer_batches"
    __table_args__ = (UniqueConstraint("trainer_id", "batch_id", name="uq_trainer_batch"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trainer_id: Mapped[int] = mapped_column(ForeignKey("trainers.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    trainer: Mapped["Trainer"] = relationship(back_populates="batch_assignments")
    batch: Mapped["Batch"] = relationship(back_populates="trainer_assignments")


class LearnerBatch(Base):
    __tablename__ = "learner_batches"
    __table_args__ = (
        Index("idx_lb_learner_active", "learner_id", "is_active"),
        CheckConstraint("is_active IN (0,1) AND (end_date IS NULL OR end_date >= assigned_date)",
                        name="ck_assignment_dates"),
        UniqueConstraint("learner_id", "active_slot", name="uq_active_learner"),
    )
    active_slot: Mapped[int | None] = mapped_column(
        Integer, Computed("CASE WHEN is_active THEN 1 ELSE NULL END", persisted=False)
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    learner: Mapped["Learner"] = relationship(back_populates="batch_assignments")
    batch: Mapped["Batch"] = relationship(back_populates="learner_assignments")


class LeaveApplication(Base):
    __tablename__ = "leave_applications"
    __table_args__ = (
        Index("idx_leave_learner_dates", "learner_id", "from_date", "to_date"),
        CheckConstraint("to_date >= from_date", name="ck_leave_dates"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    leave_type: Mapped[str] = mapped_column(
        SqlEnum("Full Day", "Half Day", name="leave_type_enum"),
        default="Full Day",
        nullable=False,
    )
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        SqlEnum("Pending", "Approved", "Rejected", "Cancelled", name="leave_status_enum"),
        default="Pending",
        nullable=False,
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    learner: Mapped["Learner"] = relationship(back_populates="leave_applications")
    batch: Mapped["Batch"] = relationship()
    approvals: Mapped[list["LeaveApproval"]] = relationship(back_populates="leave_application", cascade="all, delete-orphan")


class LeaveApproval(Base):
    __tablename__ = "leave_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    leave_application_id: Mapped[int] = mapped_column(ForeignKey("leave_applications.id", ondelete="CASCADE"), nullable=False)
    acted_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(
        SqlEnum("Approved", "Rejected", "Cancelled", name="leave_action_enum"),
        nullable=False,
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    acted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    leave_application: Mapped["LeaveApplication"] = relationship(back_populates="approvals")
    actor: Mapped["User"] = relationship()


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("learner_id", "batch_id", "attendance_date", name="uq_attendance_learner_batch_date"),
        CheckConstraint("attendance_date >= '1000-01-01' AND status <> ''", name="ck_attendance_day"),
        Index("ix_attendance_day", "attendance_date"),
        Index("idx_att_batch_date", "batch_id", "attendance_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    learner_id: Mapped[int] = mapped_column(ForeignKey("learners.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        SqlEnum("Present", "Absent", "Late", "On Leave", name="attendance_status_enum"),
        nullable=False,
    )
    marked_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    leave_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("leave_applications.id", ondelete="SET NULL"), nullable=True
    )
    remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    learner: Mapped["Learner"] = relationship(back_populates="attendance_records")
    batch: Mapped["Batch"] = relationship()
    marker: Mapped["User"] = relationship()
    audit_logs: Mapped[list["AttendanceAuditLog"]] = relationship(back_populates="attendance", cascade="all, delete-orphan")


class AttendanceAuditLog(Base):
    __tablename__ = "attendance_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendance_id: Mapped[int] = mapped_column(ForeignKey("attendance.id", ondelete="CASCADE"), nullable=False)
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    attendance: Mapped["Attendance"] = relationship(back_populates="audit_logs")
    actor: Mapped["User"] = relationship()


class Holiday(Base):
    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holiday_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("idx_notif_user_read", "user_id", "is_read"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notifications")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    setting_key: Mapped[str] = mapped_column(String(100), primary_key=True)
    setting_value: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
