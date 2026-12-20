from collections import defaultdict
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services.access import assignment_start, batch_scope, current_memberships, individual_assignment, scoped_records
from app.services.transactions import lock_learners
from app.services.sheets import read_sheet
from app.database import get_db
from app.deps import get_current_user, require_roles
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
from app.schemas import (
    AssignBatchesRequest,
    BatchCreate,
    BatchUpdate,
    HolidayCreate,
    LearnerCreate,
    LearnerUpdate,
    SettingsUpdate,
    TrainerCreate,
    TrainerUpdate,
    TransferBatchRequest,
)
from app.security import hash_password
from app.services.common import (
    compute_attendance_summary,
    ensure_default_settings,
    read_settings,
    generate_code,
    get_bool_setting,
    get_holiday_dates,
    get_learner_active_assignment,
    get_trainer_batch_ids,
    iter_working_days,
)

router = APIRouter(tags=["Admin & Management"])


# ==============================================================================
# DASHBOARDS (Admin, Trainer, Learner)
# ==============================================================================
@router.get("/api/admin/dashboard")
def admin_dashboard(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    today = date.today()
    total_learners = db.query(Learner).filter(Learner.status == "Active").count()
    total_trainers = db.query(Trainer).filter(Trainer.status == "Active").count()
    active_batches = db.query(Batch).filter(Batch.status == "Active").count()

    pending_leaves = db.query(LeaveApplication).filter(LeaveApplication.status == "Pending").count()

    # Overall academy attendance % (last 30 days)
    start_30 = today - timedelta(days=30)
    holidays_30 = get_holiday_dates(db, start_30, today)
    working_days_30 = iter_working_days(start_30, today, holidays_30)
    records_30 = db.query(Attendance.batch_id, Attendance.attendance_date, Attendance.status).filter(
        Attendance.attendance_date >= start_30, Attendance.attendance_date <= today).all()
    by_day, by_batch = defaultdict(list), defaultdict(list)
    for record in records_30:
        by_day[record.attendance_date].append(record)
        by_batch[record.batch_id].append(record)
    present_today = sum(r.status in ("Present", "Late") for r in by_day[today])
    absent_today = sum(r.status == "Absent" for r in by_day[today])
    on_leave_today = sum(r.status == "On Leave" for r in by_day[today])

    # Aggregate across active learners
    total_working_slots = len(working_days_30) * max(total_learners, 1)
    overall_summary = compute_attendance_summary(records_30, total_working_slots)

    # Batch breakdown
    batches = db.query(Batch).order_by(Batch.id).all()
    batch_stats = []
    counts = dict(db.query(LearnerBatch.batch_id, func.count()).filter(
        LearnerBatch.is_active.is_(True)).group_by(LearnerBatch.batch_id).all())
    for b in batches:
        b_learners = counts.get(b.id, 0)
        b_recs = by_batch[b.id]
        b_days = len(iter_working_days(max(b.start_date, start_30), today, holidays_30)) * max(b_learners, 1)
        b_sum = compute_attendance_summary(b_recs, b_days)
        batch_stats.append(
            {
                "batch_id": b.id,
                "batch_code": b.batch_code,
                "batch_name": b.batch_name,
                "course_name": b.course_name,
                "status": b.status,
                "learner_count": b_learners,
                "attendance_percentage": b_sum["attendance_percentage"],
            }
        )

    # Recorded dates in the last ten calendar days
    trend = []
    for offset in range(9, -1, -1):
        d = today - timedelta(days=offset)
        day_recs = by_day[d]
        if not day_recs:
            continue
        trend.append(
            {
                "date": d.isoformat(),
                "present": sum(1 for r in day_recs if r.status == "Present"),
                "late": sum(1 for r in day_recs if r.status == "Late"),
                "absent": sum(1 for r in day_recs if r.status == "Absent"),
                "on_leave": sum(1 for r in day_recs if r.status == "On Leave"),
            }
        )

    # Recent pending leaves
    recent_leaves_rows = (
        db.query(LeaveApplication, Learner, Batch)
        .join(Learner, LeaveApplication.learner_id == Learner.id)
        .join(Batch, LeaveApplication.batch_id == Batch.id)
        .filter(LeaveApplication.status == "Pending")
        .order_by(LeaveApplication.submitted_at.desc())
        .limit(5)
        .all()
    )
    recent_pending_leaves = [
        {
            "id": la.id,
            "learner_name": lrn.full_name,
            "learner_code": lrn.learner_code,
            "batch_name": b.batch_name,
            "leave_type": la.leave_type,
            "from_date": la.from_date.isoformat(),
            "to_date": la.to_date.isoformat(),
            "reason": la.reason,
            "submitted_at": la.submitted_at.isoformat(),
        }
        for la, lrn, b in recent_leaves_rows
    ]

    return {
        "kpis": {
            "total_learners": total_learners,
            "total_trainers": total_trainers,
            "active_batches": active_batches,
            "present_today": present_today,
            "absent_today": absent_today,
            "on_leave_today": on_leave_today,
            "pending_leaves": pending_leaves,
            "overall_attendance_percentage": overall_summary["attendance_percentage"],
        },
        "batch_stats": batch_stats,
        "trend": trend,
        "recent_pending_leaves": recent_pending_leaves,
    }


@router.get("/api/trainer/dashboard")
def trainer_dashboard(
    current_user: User = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
):
    trainer = current_user.trainer_profile
    if not trainer:
        raise HTTPException(status_code=404, detail="Trainer profile not found")

    batch_ids = get_trainer_batch_ids(db, trainer.id)
    today = date.today()
    start_30 = today - timedelta(days=30)
    holidays_30 = get_holiday_dates(db, start_30, today)

    assigned_batches = db.query(Batch).filter(Batch.id.in_(batch_ids)).all() if batch_ids else []
    total_learners = (
        db.query(LearnerBatch)
        .filter(LearnerBatch.batch_id.in_(batch_ids), LearnerBatch.is_active.is_(True))
        .count()
        if batch_ids
        else 0
    )

    today_records = (
        db.query(Attendance)
        .filter(Attendance.batch_id.in_(batch_ids), Attendance.attendance_date == today)
        .all()
        if batch_ids
        else []
    )
    present_today = sum(1 for r in today_records if r.status in ("Present", "Late"))
    absent_today = sum(1 for r in today_records if r.status == "Absent")
    on_leave_today = sum(1 for r in today_records if r.status == "On Leave")

    pending_leaves = (
        scoped_records(db.query(LeaveApplication), LeaveApplication, db, current_user)
        .filter(LeaveApplication.batch_id.in_(batch_ids), LeaveApplication.status == "Pending")
        .count()
        if batch_ids
        else 0
    )

    batch_stats = []
    for b in assigned_batches:
        visible_from = max(start_30, assignment_start(db, current_user, b.id))
        b_learners = db.query(LearnerBatch).filter(LearnerBatch.batch_id == b.id, LearnerBatch.is_active.is_(True)).count()
        b_recs = (
            db.query(Attendance)
            .filter(
                Attendance.batch_id == b.id,
                Attendance.attendance_date >= visible_from,
                Attendance.attendance_date <= today,
            )
            .all()
        )
        b_days = len(iter_working_days(max(b.start_date, visible_from), today, holidays_30)) * max(b_learners, 1)
        b_sum = compute_attendance_summary(b_recs, b_days)
        batch_stats.append(
            {
                "batch_id": b.id,
                "batch_code": b.batch_code,
                "batch_name": b.batch_name,
                "course_name": b.course_name,
                "status": b.status,
                "learner_count": b_learners,
                "attendance_percentage": b_sum["attendance_percentage"],
            }
        )

    return {
        "kpis": {
            "assigned_batches": len(assigned_batches),
            "total_learners": total_learners,
            "present_today": present_today,
            "absent_today": absent_today,
            "approved_leaves_today": on_leave_today,
            "pending_leaves": pending_leaves,
        },
        "batch_stats": batch_stats,
        "can_approve_leave": get_bool_setting(db, "trainer_can_approve_leave", True),
    }


@router.get("/api/learner/dashboard")
def learner_dashboard(
    current_user: User = Depends(require_roles("learner")),
    db: Session = Depends(get_db),
):
    learner = current_user.learner_profile
    if not learner:
        raise HTTPException(status_code=404, detail="Learner profile not found")

    active_lb = get_learner_active_assignment(db, learner.id)
    batch = db.query(Batch).filter(Batch.id == active_lb.batch_id).first() if active_lb else None

    today = date.today()
    start_date = batch.start_date if batch else learner.joining_date
    end_date = min(today, batch.end_date) if batch else today
    if end_date < start_date:
        end_date = start_date

    holidays = get_holiday_dates(db, start_date, end_date)
    working_days = iter_working_days(start_date, end_date, holidays)

    records = (
        db.query(Attendance)
        .filter(Attendance.learner_id == learner.id, Attendance.attendance_date <= today)
        .order_by(Attendance.attendance_date.desc())
        .all()
    )
    summary = compute_attendance_summary(records, len(working_days))
    pending_leaves = (
        db.query(LeaveApplication)
        .filter(LeaveApplication.learner_id == learner.id, LeaveApplication.status == "Pending")
        .count()
    )

    recent_history = [
        {
            "id": r.id,
            "date": r.attendance_date.isoformat(),
            "status": r.status,
            "remarks": r.remarks,
        }
        for r in records[:10]
    ]

    return {
        "learner": {
            "id": learner.id,
            "learner_code": learner.learner_code,
            "full_name": learner.full_name,
            "batch_id": batch.id if batch else None,
            "batch_name": batch.batch_name if batch else "Unassigned",
            "course_name": batch.course_name if batch else "-",
        },
        "summary": {
            **summary,
            "pending_leave_applications": pending_leaves,
        },
        "recent_history": recent_history,
    }


# ==============================================================================
# BATCH MANAGEMENT
# ==============================================================================
def _serialize_batch(db: Session, batch: Batch) -> dict:
    learner_count = (
        db.query(LearnerBatch)
        .filter(LearnerBatch.batch_id == batch.id, LearnerBatch.is_active.is_(True))
        .count()
    )
    trainer_rows = (
        db.query(Trainer)
        .join(TrainerBatch, TrainerBatch.trainer_id == Trainer.id)
        .filter(TrainerBatch.batch_id == batch.id, TrainerBatch.is_active.is_(True))
        .all()
    )
    return {
        "id": batch.id,
        "batch_code": batch.batch_code,
        "batch_name": batch.batch_name,
        "course_name": batch.course_name,
        "start_date": batch.start_date.isoformat(),
        "end_date": batch.end_date.isoformat(),
        "status": batch.status,
        "learner_count": learner_count,
        "trainers": [
            {"id": t.id, "trainer_code": t.trainer_code, "full_name": t.full_name}
            for t in trainer_rows
        ],
    }


@router.get("/api/batches")
def list_batches(
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    query = db.query(Batch).order_by(Batch.id.desc())
    if current_user.role == "trainer":
        if not current_user.trainer_profile:
            return []
        batch_ids = get_trainer_batch_ids(db, current_user.trainer_profile.id)
        if not batch_ids:
            return []
        query = query.filter(Batch.id.in_(batch_ids))
    return [_serialize_batch(db, b) for b in query.all()]


@router.post("/api/batches")
def create_batch(
    payload: BatchCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date")
    if db.query(Batch).filter(Batch.batch_name == payload.batch_name.strip()).first():
        raise HTTPException(status_code=400, detail="A batch with this name already exists")

    batch = Batch(
        batch_code=generate_code(db, Batch, "batch_code", "BAT"),
        batch_name=payload.batch_name.strip(),
        course_name=payload.course_name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch)


@router.put("/api/batches/{batch_id}")
def update_batch(
    batch_id: int,
    payload: BatchUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    if payload.batch_name is not None:
        conflict = db.query(Batch).filter(Batch.batch_name == payload.batch_name.strip(), Batch.id != batch_id).first()
        if conflict:
            raise HTTPException(status_code=400, detail="Batch name already in use")
        batch.batch_name = payload.batch_name.strip()
    if payload.course_name is not None:
        batch.course_name = payload.course_name.strip()
    if payload.start_date is not None:
        batch.start_date = payload.start_date
    if payload.end_date is not None:
        batch.end_date = payload.end_date
    if batch.end_date < batch.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date")
    if payload.status is not None:
        batch.status = payload.status

    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch)


@router.get("/api/batches/{batch_id}/learners")
def list_batch_learners(
    batch_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    batch_scope(db, current_user, batch_id)
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    rows = (
        db.query(Learner, User, LearnerBatch)
        .join(User, Learner.user_id == User.id)
        .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
        .filter(LearnerBatch.batch_id == batch_id, LearnerBatch.is_active.is_(True))
        .order_by(Learner.learner_code)
        .all()
    )
    return [
        {
            "id": lrn.id,
            "learner_code": lrn.learner_code,
            "full_name": lrn.full_name,
            "email": usr.email,
            "mobile": lrn.mobile,
            "joining_date": lrn.joining_date.isoformat(),
            "assigned_date": lb.assigned_date.isoformat(),
            "status": lrn.status,
        }
        for lrn, usr, lb in rows
    ]


# ==============================================================================
# TRAINER MANAGEMENT
# ==============================================================================
def _serialize_trainer(db: Session, trainer: Trainer) -> dict:
    assigned = (
        db.query(Batch)
        .join(TrainerBatch, TrainerBatch.batch_id == Batch.id)
        .filter(TrainerBatch.trainer_id == trainer.id, TrainerBatch.is_active.is_(True))
        .all()
    )
    return {
        "id": trainer.id,
        "user_id": trainer.user_id,
        "trainer_code": trainer.trainer_code,
        "full_name": trainer.full_name,
        "email": trainer.user.email,
        "username": trainer.user.username,
        "mobile": trainer.mobile,
        "status": trainer.status,
        "batches": [{"id": b.id, "batch_code": b.batch_code, "batch_name": b.batch_name} for b in assigned],
    }


@router.get("/api/trainers")
def list_trainers(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    trainers = db.query(Trainer).order_by(Trainer.id.desc()).all()
    return [_serialize_trainer(db, t) for t in trainers]


@router.post("/api/trainers")
def create_trainer(
    payload: TrainerCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    email_clean = payload.email.strip().lower()
    username_clean = (payload.username or email_clean.split("@")[0]).strip()
    if db.query(User).filter((User.email == email_clean) | (User.username == username_clean)).first():
        raise HTTPException(status_code=400, detail="Email or username already exists")

    user = User(
        username=username_clean,
        email=email_clean,
        password_hash=hash_password(payload.password),
        role="trainer",
        is_active=True,
    )
    db.add(user)
    db.flush()

    trainer = Trainer(
        user_id=user.id,
        trainer_code=generate_code(db, Trainer, "trainer_code", "TRN"),
        full_name=payload.full_name.strip(),
        mobile=payload.mobile.strip(),
        status="Active",
    )
    db.add(trainer)
    db.flush()

    if payload.batch_ids:
        _apply_trainer_batches(db, trainer.id, payload.batch_ids)

    db.commit()
    db.refresh(trainer)
    return _serialize_trainer(db, trainer)


@router.put("/api/trainers/{trainer_id}")
def update_trainer(
    trainer_id: int,
    payload: TrainerUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    trainer = db.query(Trainer).filter(Trainer.id == trainer_id).first()
    if not trainer:
        raise HTTPException(status_code=404, detail="Trainer not found")

    if payload.full_name is not None:
        trainer.full_name = payload.full_name.strip()
    if payload.mobile is not None:
        trainer.mobile = payload.mobile.strip()
    if payload.email is not None:
        email_clean = payload.email.strip().lower()
        conflict = db.query(User).filter(User.email == email_clean, User.id != trainer.user_id).first()
        if conflict:
            raise HTTPException(status_code=400, detail="Email already in use")
        trainer.user.email = email_clean
    if payload.status is not None:
        trainer.status = payload.status
        trainer.user.is_active = payload.status == "Active"

    db.commit()
    db.refresh(trainer)
    return _serialize_trainer(db, trainer)


def _apply_trainer_batches(db: Session, trainer_id: int, batch_ids: list[int]) -> None:
    allow_multi = get_bool_setting(db, "allow_multiple_trainers_per_batch", True)
    existing = db.query(TrainerBatch).filter_by(trainer_id=trainer_id).all()
    retained = set()
    for link in existing:
        if link.batch_id in batch_ids and link.is_active:
            retained.add(link.batch_id)
        else:
            db.delete(link)
    db.flush()
    for bid in set(batch_ids) - retained:
        batch = db.query(Batch).filter(Batch.id == bid).first()
        if not batch:
            raise HTTPException(status_code=404, detail=f"Batch {bid} not found")
        if not allow_multi:
            other = (
                db.query(TrainerBatch)
                .filter(TrainerBatch.batch_id == bid, TrainerBatch.trainer_id != trainer_id, TrainerBatch.is_active.is_(True))
                .first()
            )
            if other:
                raise HTTPException(
                    status_code=400,
                    detail=f"Batch '{batch.batch_name}' already has an assigned trainer and multi-trainer mode is disabled",
                )
        db.add(TrainerBatch(trainer_id=trainer_id, batch_id=bid, is_active=True))


@router.post("/api/trainers/{trainer_id}/assign-batches")
def assign_trainer_batches(
    trainer_id: int,
    payload: AssignBatchesRequest,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    trainer = db.query(Trainer).filter(Trainer.id == trainer_id).first()
    if not trainer:
        raise HTTPException(status_code=404, detail="Trainer not found")
    _apply_trainer_batches(db, trainer_id, payload.batch_ids)
    db.commit()
    db.refresh(trainer)
    return _serialize_trainer(db, trainer)


# ==============================================================================
# LEARNER MANAGEMENT & BATCH TRANSFERS
# ==============================================================================
def _serialize_learner(db: Session, learner: Learner) -> dict:
    active_lb = get_learner_active_assignment(db, learner.id)
    batch = db.query(Batch).filter(Batch.id == active_lb.batch_id).first() if active_lb else None
    return {
        "id": learner.id,
        "user_id": learner.user_id,
        "learner_code": learner.learner_code,
        "full_name": learner.full_name,
        "email": learner.user.email,
        "username": learner.user.username,
        "mobile": learner.mobile,
        "joining_date": learner.joining_date.isoformat(),
        "status": learner.status,
        "batch_id": batch.id if batch else None,
        "batch_name": batch.batch_name if batch else None,
        "course_name": batch.course_name if batch else None,
    }


@router.get("/api/learners")
def list_learners(
    batch_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    query = db.query(Learner)
    if current_user.role == "trainer":
        ids = current_memberships(db, current_user, batch_id).with_entities(LearnerBatch.learner_id)
        query = query.filter(Learner.id.in_(ids))
    learners = query.order_by(Learner.id.desc()).all()
    results = [_serialize_learner(db, lrn) for lrn in learners]
    if current_user.role == "trainer":
        allowed = batch_scope(db, current_user, batch_id)
        return [r for r in results if r["batch_id"] in allowed]
    if batch_id is not None:
        results = [r for r in results if r["batch_id"] == batch_id]
    return results


@router.post("/api/learners")
def create_learner(
    payload: LearnerCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    email_clean = payload.email.strip().lower()
    username_clean = (payload.username or email_clean.split("@")[0]).strip()
    if db.query(User).filter((User.email == email_clean) | (User.username == username_clean)).first():
        raise HTTPException(status_code=400, detail="Email or username already exists")

    batch = None
    if payload.batch_id is not None:
        batch = db.query(Batch).filter(Batch.id == payload.batch_id).first()
        if not batch:
            raise HTTPException(status_code=404, detail="Selected batch not found")

    user = User(
        username=username_clean,
        email=email_clean,
        password_hash=hash_password(payload.password),
        role="learner",
        is_active=True,
    )
    db.add(user)
    db.flush()

    learner = Learner(
        user_id=user.id,
        learner_code=generate_code(db, Learner, "learner_code", "LRN"),
        full_name=payload.full_name.strip(),
        mobile=payload.mobile.strip(),
        joining_date=payload.joining_date,
        status="Active",
    )
    db.add(learner)
    db.flush()

    if batch:
        db.add(
            LearnerBatch(
                learner_id=learner.id,
                batch_id=batch.id,
                assigned_date=payload.joining_date,
                is_active=True,
            )
        )

    db.commit()
    db.refresh(learner)
    return _serialize_learner(db, learner)


@router.put("/api/learners/{learner_id}")
def update_learner(
    learner_id: int,
    payload: LearnerUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found")

    if payload.full_name is not None:
        learner.full_name = payload.full_name.strip()
    if payload.mobile is not None:
        learner.mobile = payload.mobile.strip()
    if payload.joining_date is not None:
        learner.joining_date = payload.joining_date
    if payload.email is not None:
        email_clean = payload.email.strip().lower()
        conflict = db.query(User).filter(User.email == email_clean, User.id != learner.user_id).first()
        if conflict:
            raise HTTPException(status_code=400, detail="Email already in use")
        learner.user.email = email_clean
    if payload.status is not None:
        learner.status = payload.status
        learner.user.is_active = payload.status == "Active"

    db.commit()
    db.refresh(learner)
    return _serialize_learner(db, learner)


@router.post("/api/learners/{learner_id}/transfer-batch")
def transfer_learner_batch(
    learner_id: int,
    payload: TransferBatchRequest,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Transfer learner to a new batch while preserving historical LearnerBatch and Attendance records."""
    lock_learners(db, [learner_id])
    learner = db.query(Learner).filter(Learner.id == learner_id).first()
    if not learner:
        raise HTTPException(status_code=404, detail="Learner not found")

    new_batch = db.query(Batch).filter(Batch.id == payload.batch_id).first()
    if not new_batch:
        raise HTTPException(status_code=404, detail="Target batch not found")

    transfer_date = payload.assigned_date or date.today()
    current_lb = get_learner_active_assignment(db, learner.id)
    # Temporary safety gate: no backdating, scheduling or movement of existing records.
    if transfer_date != date.today() or not new_batch.start_date <= transfer_date <= new_batch.end_date:
        raise HTTPException(409, "Transfer requires a current date in the target batch")
    if transfer_date < learner.joining_date or (current_lb and (
            current_lb.batch_id == new_batch.id or current_lb.assigned_date >= transfer_date)):
        raise HTTPException(409, "Assignment already exists or transfer date is ambiguous")
    closed_overlap = db.query(LearnerBatch).filter(
        LearnerBatch.learner_id == learner.id, LearnerBatch.is_active.is_(False),
        LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= transfer_date)).first()
    marks = db.query(Attendance).filter(Attendance.learner_id == learner.id,
                                        Attendance.attendance_date >= transfer_date).first()
    leave = db.query(LeaveApplication).filter(
        LeaveApplication.learner_id == learner.id, LeaveApplication.to_date >= transfer_date,
        LeaveApplication.status.in_(["Pending", "Approved"])).first()
    if marks or leave or closed_overlap:
        raise HTTPException(409, "Attendance, leave or assignment history requires review before transfer")
    if current_lb:
        current_lb.is_active = False
        current_lb.end_date = transfer_date - timedelta(days=1)
        db.flush()

    db.add(
        LearnerBatch(
            learner_id=learner.id,
            batch_id=new_batch.id,
            assigned_date=transfer_date,
            is_active=True,
        )
    )
    db.commit()
    db.refresh(learner)
    return _serialize_learner(db, learner)


@router.get("/api/learners/{learner_id}/batch-history")
def learner_batch_history(
    learner_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    filters = [LearnerBatch.learner_id == learner_id]
    if current_user.role == "trainer":
        assignment = individual_assignment(db, current_user, learner_id)
        filters.append(LearnerBatch.id == assignment.id)
    rows = (
        db.query(LearnerBatch, Batch)
        .join(Batch, LearnerBatch.batch_id == Batch.id)
        .filter(*filters)
        .order_by(LearnerBatch.assigned_date.desc(), LearnerBatch.id.desc())
        .all()
    )
    return [
        {
            "id": lb.id,
            "batch_id": b.id,
            "batch_code": b.batch_code,
            "batch_name": b.batch_name,
            "course_name": b.course_name,
            "assigned_date": lb.assigned_date.isoformat(),
            "end_date": lb.end_date.isoformat() if lb.end_date else None,
            "is_active": lb.is_active,
        }
        for lb, b in rows
    ]


@router.get("/api/learners/import-template")
def download_learner_import_template(_: User = Depends(require_roles("admin"))):
    wb = Workbook()
    ws = wb.active
    ws.title = "Learners"
    ws.append(["full_name", "email", "mobile", "batch_name", "joining_date", "password"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=learner_import_template.xlsx"},
    )


@router.post("/api/learners/import")
async def import_learners(
    file: UploadFile = File(...),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = await read_sheet(file)
    created = 0
    errors: list[str] = []
    for idx, row in enumerate(rows, start=2):
        full_name = row.get("full_name", "")
        email = row.get("email", "").lower()
        mobile = row.get("mobile", "") or "+91-0000000000"
        batch_name = row.get("batch_name", "")
        joining_str = row.get("joining_date", "") or date.today().isoformat()
        password = row.get("password", "")
        if len(password) < 6 or len(password.encode()) > 72:
            errors.append(f"Row {idx}: supply a password of 6 or more characters and at most 72 bytes")
            continue

        if not full_name or not email:
            errors.append(f"Row {idx}: full_name and email are required")
            continue
        if db.query(User).filter(User.email == email).first():
            errors.append(f"Row {idx}: email '{email}' already exists")
            continue

        batch = db.query(Batch).filter(Batch.batch_name == batch_name).first() if batch_name else None
        if batch_name and not batch:
            errors.append(f"Row {idx}: batch '{batch_name}' not found")
            continue

        try:
            j_date = date.fromisoformat(joining_str[:10])
        except ValueError:
            j_date = date.today()

        username = email.split("@")[0]
        if db.query(User).filter(User.username == username).first():
            username = f"{username}_{idx}"

        usr = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="learner",
            is_active=True,
        )
        db.add(usr)
        db.flush()

        lrn = Learner(
            user_id=usr.id,
            learner_code=generate_code(db, Learner, "learner_code", "LRN"),
            full_name=full_name,
            mobile=mobile,
            joining_date=j_date,
            status="Active",
        )
        db.add(lrn)
        db.flush()

        if batch:
            db.add(LearnerBatch(learner_id=lrn.id, batch_id=batch.id, assigned_date=j_date, is_active=True))
        created += 1

    db.commit()
    return {"created": created, "errors": errors}


# ==============================================================================
# HOLIDAYS & SYSTEM SETTINGS
# ==============================================================================
@router.get("/api/holidays")
def list_holidays(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(Holiday).order_by(Holiday.holiday_date.asc()).all()
    return [
        {
            "id": h.id,
            "holiday_date": h.holiday_date.isoformat(),
            "title": h.title,
            "description": h.description,
        }
        for h in rows
    ]


@router.post("/api/holidays")
def create_holiday(
    payload: HolidayCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Holiday).filter(Holiday.holiday_date == payload.holiday_date).first():
        raise HTTPException(status_code=400, detail="A holiday is already configured for this date")
    holiday = Holiday(
        holiday_date=payload.holiday_date,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
    )
    db.add(holiday)
    db.commit()
    db.refresh(holiday)
    return {
        "id": holiday.id,
        "holiday_date": holiday.holiday_date.isoformat(),
        "title": holiday.title,
        "description": holiday.description,
    }


@router.delete("/api/holidays/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    holiday = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not holiday:
        raise HTTPException(status_code=404, detail="Holiday not found")
    db.delete(holiday)
    db.commit()
    return {"message": "Holiday removed"}


@router.get("/api/settings")
def get_settings_endpoint(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    raw = read_settings(db)
    return {
        "trainer_can_approve_leave": raw.get("trainer_can_approve_leave", "true").lower() == "true",
        "trainer_correction_window_days": int(raw.get("trainer_correction_window_days", "3")),
        "allow_past_date_leave": raw.get("allow_past_date_leave", "false").lower() == "true",
        "allow_multiple_trainers_per_batch": raw.get("allow_multiple_trainers_per_batch", "true").lower() == "true",
    }


@router.put("/api/settings")
def update_settings_endpoint(
    payload: SettingsUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    from app.models import SystemSetting

    ensure_default_settings(db)
    updates = {}
    if payload.trainer_can_approve_leave is not None:
        updates["trainer_can_approve_leave"] = str(payload.trainer_can_approve_leave).lower()
    if payload.trainer_correction_window_days is not None:
        updates["trainer_correction_window_days"] = str(payload.trainer_correction_window_days)
    if payload.allow_past_date_leave is not None:
        updates["allow_past_date_leave"] = str(payload.allow_past_date_leave).lower()
    if payload.allow_multiple_trainers_per_batch is not None:
        updates["allow_multiple_trainers_per_batch"] = str(payload.allow_multiple_trainers_per_batch).lower()

    for key, val in updates.items():
        row = db.query(SystemSetting).filter(SystemSetting.setting_key == key).first()
        if row:
            row.setting_value = val
    db.commit()
    return get_settings_endpoint(db=db)
