"""Serialize dependent writes on stable learner rows, including absent child rows."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Batch, Learner, LearnerBatch, LeaveApplication
from app.services.access import scoped_records


def lock_learners(db: Session, ids):
    ordered = sorted(set(ids))
    if not ordered:
        raise HTTPException(422, "Select at least one learner")
    locked = (db.query(Learner.id).filter(Learner.id.in_(ordered))
              .order_by(Learner.id).with_for_update().all())
    if len(locked) != len(ordered):
        raise HTTPException(403, "Learner unavailable")


def require_interval(db, learner_id, batch_id, start, end):
    if not db.query(LearnerBatch.id).join(LearnerBatch.learner).join(LearnerBatch.batch).filter(
        Learner.joining_date <= start, Batch.start_date <= start, Batch.end_date >= end,
        LearnerBatch.learner_id == learner_id, LearnerBatch.batch_id == batch_id,
        LearnerBatch.assigned_date <= start,
        LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= end),
    ).first():
        raise HTTPException(409, "The dates fall outside the batch assignment")


def pending_for_update(db, user, leave_id):
    query = scoped_records(db.query(LeaveApplication), LeaveApplication, db, user).filter_by(id=leave_id)
    ref = query.with_entities(LeaveApplication.learner_id).first()
    if not ref:
        raise HTTPException(404, "Leave application not found")
    lock_learners(db, [ref[0]])
    row = query.populate_existing().with_for_update().first()
    if not row:
        raise HTTPException(404, "Leave application not found")
    if row.status != "Pending":
        raise HTTPException(409, "Leave has already been decided or cancelled")
    return row
