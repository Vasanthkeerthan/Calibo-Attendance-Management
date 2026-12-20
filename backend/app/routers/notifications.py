from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Attendance, Batch, Learner, LearnerBatch, LeaveApplication, Notification, User
from app.services.access import authorized_starts, batch_scope, scoped_records
from app.services.common import academy_today, create_unique_notification, get_holiday_dates, is_non_working_day

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def visible_notifications(db: Session, user: User):
    query = db.query(Notification).filter(Notification.user_id == user.id)
    if user.role == "trainer":
        leaves = scoped_records(db.query(LeaveApplication.id), LeaveApplication, db, user)
        starts = authorized_starts(db, user)
        allowed_batches = list(starts)
        query = query.filter(
            ((Notification.type == "leave_submitted") & Notification.reference_id.in_(leaves))
            | ((Notification.type == "attendance_missing") & Notification.reference_id.in_(allowed_batches))
        )
    return query


@router.get("")
def list_notifications(
    category: str | None = None,
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = visible_notifications(db, current_user)
    if category == "leave":
        query = query.filter(Notification.type.like("leave_%"))
    elif category == "attendance":
        query = query.filter(Notification.type.like("attendance_%"))
    elif category == "system":
        query = query.filter(~Notification.type.like("leave_%"), ~Notification.type.like("attendance_%"))
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).limit(40).all()
    unread_count = (
        visible_notifications(db, current_user).filter(Notification.is_read.is_(False)).count()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "type": n.type,
                "category": "leave" if n.type.startswith("leave_") else ("attendance" if n.type.startswith("attendance_") else "system"),
                "reference_id": n.reference_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/sync-alerts")
def sync_operational_alerts(
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    """Generate deduplicated in-app notifications for missing attendance today in authorized batches."""
    today = academy_today()
    if is_non_working_day(today, get_holiday_dates(db, today, today)):
        return {"created": 0}
    scope = batch_scope(db, current_user)
    batches_q = db.query(Batch).filter(Batch.status == "Active", Batch.start_date <= today, Batch.end_date >= today)
    if scope is not None:
        if not scope:
            return {"created": 0}
        batches_q = batches_q.filter(Batch.id.in_(scope))
    created = 0
    for b in batches_q.all():
        eligible = (
            db.query(LearnerBatch.id)
            .join(Learner, Learner.id == LearnerBatch.learner_id)
            .filter(
                LearnerBatch.batch_id == b.id,
                LearnerBatch.assigned_date <= today,
                LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= today),
                Learner.status == "Active",
                Learner.joining_date <= today,
            )
            .count()
        )
        if not eligible:
            continue
        marked = db.query(Attendance.id).filter(Attendance.batch_id == b.id, Attendance.attendance_date == today).count()
        if marked < eligible:
            n = create_unique_notification(
                db,
                current_user.id,
                f"Pending Attendance: {b.batch_name}",
                f"{eligible - marked} of {eligible} learner(s) still unrecorded for {today.isoformat()}.",
                "attendance_missing",
                b.id,
            )
            if n:
                created += 1
    if created:
        db.commit()
    return {"created": created}


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        visible_notifications(db, current_user)
        .filter(Notification.id == notification_id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"message": "Marked as read"}


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visible_notifications(db, current_user).filter(Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"message": "All notifications marked as read"}
