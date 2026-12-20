import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.services.access import assignment_start, authorized_starts, batch_scope, current_memberships, individual_assignment, scoped_records
from app.services.transactions import lock_learners
from app.services.sheets import read_sheet
from app.services.calculation import Period, dates, report_bounds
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
    academy_today,
    ensure_default_settings,
    read_settings,
    generate_code,
    get_bool_setting,
    get_learner_active_assignment,
    get_trainer_batch_ids,
)

router = APIRouter(tags=["Admin & Management"])


# ==============================================================================
# DASHBOARDS (Admin, Trainer, Learner)
# ==============================================================================
@router.get("/api/admin/dashboard")
def admin_dashboard(
    month: int | None = None, year: int | None = None, batch_id: int | None = None,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    today = academy_today()
    kpi_row = db.execute(
        select(
            select(func.count(Learner.id)).where(Learner.status == "Active").scalar_subquery(),
            select(func.count(Trainer.id)).where(Trainer.status == "Active").scalar_subquery(),
            select(func.count(Batch.id)).where(Batch.status == "Active").scalar_subquery(),
        )
    ).one()
    total_learners, total_trainers, active_batches = kpi_row

    start, end = report_bounds(month, year, today)
    period = Period(db, current_user, start, end, batch_id=batch_id, today=today)
    overall_summary = period.summary(aggregate=True)
    batch_stats = period.batches_summary()
    current = period if start <= today <= end else Period(
        db, current_user, today, today, batch_id=batch_id, today=today)
    now = current.daily(today)
    present_today, absent_today, on_leave_today = now["present"] + now["late"], now["absent"], now["on_leave"]
    trend = [period.daily(day) for day in dates(max(start, min(end, today) - timedelta(days=9)), min(end, today))
             if period.by_date[day]]

    # Recent pending leaves
    recent_leaves_rows = (
        db.query(LeaveApplication, Learner, Batch)
        .join(Learner, LeaveApplication.learner_id == Learner.id)
        .join(Batch, LeaveApplication.batch_id == Batch.id)
        .filter(LeaveApplication.status == "Pending", LeaveApplication.batch_id == batch_id if batch_id is not None else True)
        .order_by(LeaveApplication.submitted_at.desc())
        .limit(5)
        .all()
    )
    if len(recent_leaves_rows) < 5:
        pending_leaves = len(recent_leaves_rows)
    else:
        pending = db.query(func.count(LeaveApplication.id)).filter(LeaveApplication.status == "Pending")
        if batch_id is not None:
            pending = pending.filter(LeaveApplication.batch_id == batch_id)
        pending_leaves = pending.scalar() or 0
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
        "summary": overall_summary,
        "today": now,
        "recent_pending_leaves": recent_pending_leaves,
    }


@router.get("/api/trainer/dashboard")
def trainer_dashboard(
    month: int | None = None, year: int | None = None, batch_id: int | None = None,
    current_user: User = Depends(require_roles("trainer")),
    db: Session = Depends(get_db),
):
    trainer = current_user.trainer_profile
    if not trainer:
        raise HTTPException(status_code=404, detail="Trainer profile not found")

    starts = authorized_starts(db, current_user, batch_id)
    batch_ids = list(starts)
    today = academy_today()
    start, end = report_bounds(month, year, today)
    period = Period(db, current_user, start, end, batch_id=batch_id, today=today, preloaded_starts=starts)
    current = period if start <= today <= end else Period(
        db, current_user, today, today, batch_id=batch_id, today=today, preloaded_starts=starts)
    now = current.daily(today)
    present_today, absent_today, on_leave_today = now["present"] + now["late"], now["absent"], now["on_leave"]
    if batch_ids:
        total_learners = (
            db.query(func.count(LearnerBatch.id))
            .filter(
                LearnerBatch.is_active.is_(True),
                LearnerBatch.batch_id.in_(batch_ids),
                LearnerBatch.assigned_date <= today,
                LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= today),
            )
            .scalar()
            or 0
        )
        pending_leaves = (
            db.query(func.count(LeaveApplication.id))
            .filter(
                LeaveApplication.status == "Pending",
                LeaveApplication.batch_id.in_(batch_ids),
                or_(
                    *(
                        and_(LeaveApplication.batch_id == b, LeaveApplication.from_date >= first)
                        for b, first in starts.items()
                    )
                ),
            )
            .scalar()
            or 0
        )
    else:
        total_learners = 0
        pending_leaves = 0

    batch_stats = period.batches_summary()
    return {
        "summary": period.summary(aggregate=True),
        "today": now,
        "kpis": {
            "assigned_batches": len(batch_ids),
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

    active_lb = (
        db.query(LearnerBatch)
        .options(joinedload(LearnerBatch.batch))
        .filter(LearnerBatch.learner_id == learner.id, LearnerBatch.is_active.is_(True))
        .first()
    )
    batch = active_lb.batch if active_lb else None

    today = academy_today()
    period = Period(db, current_user, learner.joining_date, today, learner_id=learner.id, today=today)
    summary = period.summary()
    pending_leaves = (
        db.query(LeaveApplication)
        .filter(LeaveApplication.learner_id == learner.id, LeaveApplication.status == "Pending")
        .count()
    )

    recent_history = [row for row in period.history if row["status"] not in ("Holiday", "Unmarked")][:10]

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
    batches = query.all()
    if not batches:
        return []
    ids = [b.id for b in batches]
    learner_counts = dict(
        db.query(LearnerBatch.batch_id, func.count(LearnerBatch.id))
        .filter(LearnerBatch.batch_id.in_(ids), LearnerBatch.is_active.is_(True))
        .group_by(LearnerBatch.batch_id)
        .all()
    )
    trainer_map: dict[int, list[dict]] = {bid: [] for bid in ids}
    for bid, t in (
        db.query(TrainerBatch.batch_id, Trainer)
        .join(Trainer, TrainerBatch.trainer_id == Trainer.id)
        .filter(TrainerBatch.batch_id.in_(ids), TrainerBatch.is_active.is_(True))
        .all()
    ):
        trainer_map[bid].append({"id": t.id, "trainer_code": t.trainer_code, "full_name": t.full_name})
    return [
        {
            "id": b.id,
            "batch_code": b.batch_code,
            "batch_name": b.batch_name,
            "course_name": b.course_name,
            "start_date": b.start_date.isoformat(),
            "end_date": b.end_date.isoformat(),
            "status": b.status,
            "learner_count": learner_counts.get(b.id, 0),
            "trainers": trainer_map[b.id],
        }
        for b in batches
    ]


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
    trainers = db.query(Trainer).options(joinedload(Trainer.user)).order_by(Trainer.id.desc()).all()
    if not trainers:
        return []
    ids = [t.id for t in trainers]
    batch_map: dict[int, list[dict]] = {tid: [] for tid in ids}
    for tid, b in (
        db.query(TrainerBatch.trainer_id, Batch)
        .join(Batch, TrainerBatch.batch_id == Batch.id)
        .filter(TrainerBatch.trainer_id.in_(ids), TrainerBatch.is_active.is_(True))
        .all()
    ):
        batch_map[tid].append({"id": b.id, "batch_code": b.batch_code, "batch_name": b.batch_name})
    return [
        {
            "id": t.id,
            "user_id": t.user_id,
            "trainer_code": t.trainer_code,
            "full_name": t.full_name,
            "email": t.user.email,
            "username": t.user.username,
            "mobile": t.mobile,
            "status": t.status,
            "batches": batch_map[t.id],
        }
        for t in trainers
    ]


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
    active_lb = (
        db.query(LearnerBatch)
        .options(joinedload(LearnerBatch.batch))
        .filter(LearnerBatch.learner_id == learner.id, LearnerBatch.is_active.is_(True))
        .first()
    )
    batch = active_lb.batch if active_lb else None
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
    query = db.query(Learner).options(joinedload(Learner.user))
    allowed: list[int] | None = None
    if current_user.role == "trainer":
        allowed = batch_scope(db, current_user, batch_id)
        if not allowed:
            return []
        today = academy_today()
        ids = db.query(LearnerBatch.learner_id).filter(
            LearnerBatch.is_active.is_(True),
            LearnerBatch.batch_id.in_(allowed),
            LearnerBatch.assigned_date <= today,
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= today),
        )
        query = query.filter(Learner.id.in_(ids))
    elif batch_id is not None:
        ids = db.query(LearnerBatch.learner_id).filter(
            LearnerBatch.is_active.is_(True),
            LearnerBatch.batch_id == batch_id,
        )
        query = query.filter(Learner.id.in_(ids))

    learners = query.order_by(Learner.id.desc()).all()
    if not learners:
        return []
    learner_ids = [lrn.id for lrn in learners]
    active_map: dict[int, Batch] = {}
    for lid, b in (
        db.query(LearnerBatch.learner_id, Batch)
        .join(Batch, LearnerBatch.batch_id == Batch.id)
        .filter(LearnerBatch.learner_id.in_(learner_ids), LearnerBatch.is_active.is_(True))
        .all()
    ):
        active_map[lid] = b
    results = []
    for lrn in learners:
        batch = active_map.get(lrn.id)
        if allowed is not None and (not batch or batch.id not in allowed):
            continue
        results.append({
            "id": lrn.id,
            "user_id": lrn.user_id,
            "learner_code": lrn.learner_code,
            "full_name": lrn.full_name,
            "email": lrn.user.email,
            "username": lrn.user.username,
            "mobile": lrn.mobile,
            "joining_date": lrn.joining_date.isoformat(),
            "status": lrn.status,
            "batch_id": batch.id if batch else None,
            "batch_name": batch.batch_name if batch else None,
            "course_name": batch.course_name if batch else None,
        })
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

    transfer_date = payload.assigned_date or academy_today()
    current_lb = get_learner_active_assignment(db, learner.id)
    # Temporary safety gate: no backdating, scheduling or movement of existing records.
    if transfer_date != academy_today() or not new_batch.start_date <= transfer_date <= new_batch.end_date:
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
    return _process_learner_import(db, rows, preview=False)


@router.post("/api/learners/import-preview")
async def preview_learners(
    file: UploadFile = File(...),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return _process_learner_import(db, await read_sheet(file), preview=True)


def _process_learner_import(db, rows, *, preview):
    # Validate all rows before hashing credentials or creating accounts.
    staged, errors = [], []
    seen, usernames = set(), set()
    for idx, row in enumerate(rows, start=2):
        name = row.get("batch_name")
        batches = db.query(Batch).filter(Batch.batch_name == name).limit(2).all() if name else []
        if name and len(batches) != 1:
            errors.append(f"Row {idx}: batch not found or ambiguous")
            continue
        batch = batches[0] if batches else None
        try:
            learner = LearnerCreate(
                full_name=row.get("full_name"), email=row.get("email", "").lower(),
                mobile=row.get("mobile"), password=row.get("password"),
                joining_date=date.fromisoformat(row.get("joining_date", "")),
            )
        except ValueError:
            errors.append(f"Row {idx}: check name, email, mobile, password and joining date")
            continue
        email = learner.email
        if len(email) > 191 or len(learner.password.encode()) > 72:
            errors.append(f"Row {idx}: email or password exceeds storage limits")
            continue
        if email in seen or db.query(User.id).filter(User.email == email).first():
            errors.append(f"Row {idx}: duplicate email")
            continue
        seen.add(email)
        base = email.split("@")[0][:64]
        username = base
        suffix = idx
        while username in usernames or db.query(User.id).filter(User.username == username).first():
            username = f"{base[:52]}_{suffix}"
            suffix += 1
        usernames.add(username)
        staged.append((learner, batch, username))

    if preview or errors:
        return {"created": 0, "valid_count": len(staged), "error_count": len(errors),
                "can_import": bool(staged) and not errors, "errors": errors[:50]}

    created = 0
    for learner, batch, username in staged:
        email, password = learner.email, learner.password
        full_name, mobile, j_date = learner.full_name, learner.mobile, learner.joining_date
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
