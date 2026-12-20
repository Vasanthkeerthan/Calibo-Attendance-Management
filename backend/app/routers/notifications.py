from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import LeaveApplication, Notification, User
from app.services.access import authorized_starts, scoped_records
from app.services.common import academy_today, create_unique_notification
from app.routers.operations import submission_tracker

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
    db.query(User.id).filter_by(id=current_user.id).with_for_update().one()
    tracker = submission_tracker(today, current_user, db)
    created = 0
    for batch in tracker["batches"]:
        if batch["missing_count"]:
            n = create_unique_notification(
                db, current_user.id,
                f"Pending Attendance {today}: {batch['batch_name']}"[:150],
                f"{batch['missing_count']} of {batch['eligible_learners']} learner(s) still unrecorded for {today}.",
                "attendance_missing", batch["batch_id"],
            )
            if n:
                created += 1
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
