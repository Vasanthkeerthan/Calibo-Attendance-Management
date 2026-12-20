"""Attendance Intelligence 2.0 API routes — strictly RBAC and object-scoped."""
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import User
from app.services.intelligence import (
    build_attendance_commitment,
    build_batch_comparison,
    build_heatmap,
    build_learner_360,
    build_punctuality_intelligence,
    build_risk_review,
)

router = APIRouter(prefix="/api/intelligence", tags=["Attendance Intelligence"])


@router.get("/risk-review")
def get_risk_review(
    batch_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_absences: int = Query(default=3, ge=1, le=60),
    min_consecutive_absent: int = Query(default=2, ge=1, le=30),
    min_late: int = Query(default=3, ge=1, le=60),
    trend_drop_points: float = Query(default=10.0, ge=1.0, le=50.0),
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    return build_risk_review(
        db,
        current_user,
        batch_id=batch_id,
        start_date=start_date,
        end_date=end_date,
        min_absences=min_absences,
        min_consecutive_absent=min_consecutive_absent,
        min_late=min_late,
        trend_drop_points=trend_drop_points,
    )


@router.get("/heatmap")
def get_heatmap(
    batch_id: int | None = None,
    learner_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    days: int = Query(default=90, ge=7, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_heatmap(
        db,
        current_user,
        batch_id=batch_id,
        learner_id=learner_id,
        start_date=start_date,
        end_date=end_date,
        days_count=days,
    )


@router.get("/learner-360/{learner_id}")
def get_learner_360(
    learner_id: int,
    days: int = Query(default=90, ge=14, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_learner_360(db, current_user, learner_id, days_count=days)


@router.get("/commitment")
def get_attendance_commitment(
    current_user: User = Depends(require_roles("learner")),
    db: Session = Depends(get_db),
):
    return build_attendance_commitment(db, current_user)


@router.get("/punctuality")
def get_punctuality_intelligence(
    batch_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    return build_punctuality_intelligence(
        db, current_user, batch_id=batch_id, start_date=start_date, end_date=end_date
    )


@router.get("/batch-comparison")
def get_batch_comparison(
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    return build_batch_comparison(db, current_user, start_date=start_date, end_date=end_date)

