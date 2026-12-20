"""Backend object scopes. Only an administrator has unrestricted staff access."""
from datetime import date

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Attendance, LearnerBatch, TrainerBatch, User
from app.services.common import get_trainer_batch_ids


def batch_scope(db: Session, user: User, batch_id: int | None = None) -> list[int] | None:
    if user.role == "admin":
        return [batch_id] if batch_id is not None else None
    if user.role != "trainer" or not user.trainer_profile:
        raise HTTPException(403, "Access denied")
    allowed = get_trainer_batch_ids(db, user.trainer_profile.id)
    if batch_id is not None:
        if batch_id not in allowed:
            raise HTTPException(403, "Access denied")
        return [batch_id]
    return allowed


def assignment_start(db: Session, user: User, batch_id: int) -> date:
    """Temporary containment at day precision pending historical-access policy."""
    batch_scope(db, user, batch_id)
    if user.role == "admin":
        return date.min
    row = db.query(TrainerBatch).filter_by(trainer_id=user.trainer_profile.id,
                                          batch_id=batch_id, is_active=True).first()
    if not row or not row.assigned_at:
        raise HTTPException(403, "Access denied")
    return row.assigned_at.date()


def current_memberships(db: Session, user: User, batch_id: int | None = None):
    scope = batch_scope(db, user, batch_id)
    query = db.query(LearnerBatch).filter(LearnerBatch.is_active.is_(True))
    if scope is not None:
        query = query.filter(
            LearnerBatch.batch_id.in_(scope), LearnerBatch.assigned_date <= date.today(),
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= date.today()))
    return query


def individual_assignment(db: Session, user: User, learner_id: int):
    if user.role == "learner":
        if not user.learner_profile or learner_id != user.learner_profile.id:
            raise HTTPException(403, "Access denied")
        return db.query(LearnerBatch).filter_by(learner_id=learner_id, is_active=True).first()
    rows = current_memberships(db, user).filter_by(learner_id=learner_id).limit(2).all()
    if user.role == "trainer" and len(rows) != 1:
        raise HTTPException(403, "Access denied")
    return rows[0] if rows else None


def scoped_records(query, model, db: Session, user: User):
    if user.role == "learner":
        if not user.learner_profile:
            raise HTTPException(403, "Access denied")
        return query.filter(model.learner_id == user.learner_profile.id)
    scope = batch_scope(db, user)
    if scope is None:
        return query
    record_day = model.attendance_date if model is Attendance else model.from_date
    authorized = db.query(TrainerBatch.id).filter(
        TrainerBatch.trainer_id == user.trainer_profile.id, TrainerBatch.is_active.is_(True),
        TrainerBatch.batch_id == model.batch_id, func.date(TrainerBatch.assigned_at) <= record_day,
    ).exists()
    return query.filter(model.batch_id.in_(scope), authorized)
