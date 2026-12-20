"""Backend object scopes. Only an administrator has unrestricted staff access."""
from datetime import date

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Attendance, LearnerBatch, TrainerBatch, User
from app.services.common import academy_today, trainer_starts


def batch_scope(db: Session, user: User, batch_id: int | None = None) -> list[int] | None:
    if user.role == "admin":
        return [batch_id] if batch_id is not None else None
    return list(authorized_starts(db, user, batch_id))


def authorized_starts(db, user, batch_id=None):
    if user.role != "trainer" or not user.trainer_profile:
        raise HTTPException(403, "Access denied")
    starts = trainer_starts(db, user.trainer_profile.id)
    if batch_id is None:
        return starts
    if batch_id not in starts:
        raise HTTPException(403, "Access denied")
    return {batch_id: starts[batch_id]}


def assignment_start(db: Session, user: User, batch_id: int) -> date:
    """Temporary containment at day precision pending historical-access policy."""
    if user.role == "admin":
        return date.min
    return authorized_starts(db, user, batch_id)[batch_id]


def current_memberships(db: Session, user: User, batch_id: int | None = None):
    scope = batch_scope(db, user, batch_id)
    query = db.query(LearnerBatch).filter(LearnerBatch.is_active.is_(True))
    if scope is not None:
        query = query.filter(
            LearnerBatch.batch_id.in_(scope), LearnerBatch.assigned_date <= academy_today(),
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= academy_today()))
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
