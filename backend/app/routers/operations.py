"""Phase 2 operational productivity APIs: submission tracker, audit & activity centre, and scoped search."""
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Learner,
    LearnerBatch,
    LeaveApplication,
    LeaveApproval,
    Trainer,
    User,
)
from app.services.access import authorized_starts, batch_scope, current_memberships, scoped_records
from app.services.common import academy_today, get_holiday_dates, is_non_working_day

router = APIRouter(prefix="/api/operations", tags=["Operations & Productivity"])


@router.get("/submission-tracker")
def submission_tracker(
    target_date: date | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    day = target_date or academy_today()
    holidays = get_holiday_dates(db, day, day)
    non_working = is_non_working_day(day, holidays)

    starts = authorized_starts(db, current_user) if current_user.role == "trainer" else None
    scope = list(starts) if starts is not None else batch_scope(db, current_user)

    if scope == []:
        return {"date": day.isoformat(), "is_non_working_day": non_working, "summary": {"total_batches": 0, "completed": 0, "incomplete": 0, "pending": 0}, "batches": []}

    batches_q = db.query(Batch).filter(Batch.status == "Active", Batch.start_date <= day, Batch.end_date >= day)
    if scope is not None:
        batches_q = batches_q.filter(Batch.id.in_(scope))
    batches = batches_q.order_by(Batch.batch_name.asc()).all()
    if not batches:
        return {"date": day.isoformat(), "is_non_working_day": non_working, "summary": {"total_batches": 0, "completed": 0, "incomplete": 0, "pending": 0}, "batches": []}

    bids = [b.id for b in batches]
    eligible_counts = dict(
        db.query(LearnerBatch.batch_id, func.count(func.distinct(LearnerBatch.learner_id)))
        .join(Learner, Learner.id == LearnerBatch.learner_id)
        .filter(
            LearnerBatch.batch_id.in_(bids),
            LearnerBatch.assigned_date <= day,
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= day),
            Learner.status == "Active",
            Learner.joining_date <= day,
        )
        .group_by(LearnerBatch.batch_id)
        .all()
    )
    marked_counts = dict(
        db.query(Attendance.batch_id, func.count(Attendance.id))
        .filter(Attendance.batch_id.in_(bids), Attendance.attendance_date == day)
        .group_by(Attendance.batch_id)
        .all()
    )
    leave_counts = dict(
        db.query(LeaveApplication.batch_id, func.count(func.distinct(LeaveApplication.learner_id)))
        .filter(
            LeaveApplication.batch_id.in_(bids),
            LeaveApplication.status == "Approved",
            LeaveApplication.leave_type == "Full Day",
            LeaveApplication.from_date <= day,
            LeaveApplication.to_date >= day,
        )
        .group_by(LeaveApplication.batch_id)
        .all()
    )
    last_submitted = dict(
        db.query(Attendance.batch_id, func.max(Attendance.updated_at))
        .filter(Attendance.batch_id.in_(bids), Attendance.attendance_date == day)
        .group_by(Attendance.batch_id)
        .all()
    )

    items = []
    counts = {"completed": 0, "incomplete": 0, "pending": 0}
    for b in batches:
        eligible = eligible_counts.get(b.id, 0)
        recorded = marked_counts.get(b.id, 0)
        approved_leave = leave_counts.get(b.id, 0)
        covered = min(eligible, recorded) if eligible else recorded
        missing = max(0, eligible - max(recorded, approved_leave)) if not non_working else 0
        if non_working:
            status = "Non-Working Day"
        elif starts is not None and day < starts.get(b.id, day):
            status = "Before Assignment"
        elif eligible == 0:
            status = "No Eligible Learners"
        elif missing == 0:
            status = "Completed"
            counts["completed"] += 1
        elif recorded > 0:
            status = "Incomplete"
            counts["incomplete"] += 1
        else:
            status = "Pending"
            counts["pending"] += 1

        pct = round(100 * covered / eligible, 2) if eligible and not non_working else None
        items.append({
            "batch_id": b.id,
            "batch_code": b.batch_code,
            "batch_name": b.batch_name,
            "course_name": b.course_name,
            "status": status,
            "eligible_learners": eligible,
            "recorded_count": recorded,
            "approved_leave_count": approved_leave,
            "missing_count": missing,
            "completion_percentage": pct,
            "last_updated_at": last_submitted[b.id].isoformat() if b.id in last_submitted and last_submitted[b.id] else None,
        })

    return {
        "date": day.isoformat(),
        "is_non_working_day": non_working,
        "policy_notice": "Missing attendance submissions are never automatically converted into absences.",
        "summary": {
            "total_batches": len(items),
            **counts,
        },
        "batches": items,
    }


@router.get("/activity-centre")
def activity_centre(
    event_type: str = "",
    search: str = "",
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Authorized Admin activity feed: attendance corrections and leave decisions (no sensitive secrets)."""
    events: list[dict] = []
    q_norm = search.strip().lower()

    if event_type in ("", "attendance_correction"):
        att_rows = (
            db.query(AttendanceAuditLog, Attendance, Learner, Batch, User)
            .join(Attendance, AttendanceAuditLog.attendance_id == Attendance.id)
            .join(Learner, Attendance.learner_id == Learner.id)
            .join(Batch, Attendance.batch_id == Batch.id)
            .join(User, AttendanceAuditLog.changed_by == User.id)
            .order_by(AttendanceAuditLog.changed_at.desc(), AttendanceAuditLog.id.desc())
            .limit(300)
            .all()
        )
        for log, att, lrn, b, actor in att_rows:
            item = {
                "event_id": f"att-{log.id}",
                "event_type": "attendance_correction",
                "category": "Attendance",
                "actor": actor.username,
                "action": f"{log.old_status or 'New'} → {log.new_status}",
                "target": f"{lrn.full_name} ({lrn.learner_code})",
                "batch_name": b.batch_name,
                "record_date": att.attendance_date.isoformat(),
                "reason": log.reason or "-",
                "timestamp": log.changed_at.isoformat(),
            }
            if not q_norm or q_norm in f"{item['actor']} {item['target']} {item['batch_name']} {item['reason']} {item['action']}".lower():
                events.append(item)

    if event_type in ("", "leave_decision"):
        lv_rows = (
            db.query(LeaveApproval, LeaveApplication, Learner, Batch, User)
            .join(LeaveApplication, LeaveApproval.leave_application_id == LeaveApplication.id)
            .join(Learner, LeaveApplication.learner_id == Learner.id)
            .join(Batch, LeaveApplication.batch_id == Batch.id)
            .join(User, LeaveApproval.acted_by == User.id)
            .order_by(LeaveApproval.acted_at.desc(), LeaveApproval.id.desc())
            .limit(300)
            .all()
        )
        for ap, lv, lrn, b, actor in lv_rows:
            item = {
                "event_id": f"lv-{ap.id}",
                "event_type": "leave_decision",
                "category": "Leave",
                "actor": actor.username,
                "action": ap.action,
                "target": f"{lrn.full_name} ({lrn.learner_code})",
                "batch_name": b.batch_name,
                "record_date": f"{lv.from_date.isoformat()} to {lv.to_date.isoformat()}",
                "reason": ap.remarks or lv.reason,
                "timestamp": ap.acted_at.isoformat(),
            }
            if not q_norm or q_norm in f"{item['actor']} {item['target']} {item['batch_name']} {item['reason']} {item['action']}".lower():
                events.append(item)

    events.sort(key=lambda e: e["timestamp"], reverse=True)
    total = len(events)
    page_items = events[offset : offset + limit]
    return {
        "items": page_items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page_items) < total,
    }


@router.get("/search")
def scoped_search(
    q: str = Query(..., min_length=1, max_length=80),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permission-filtered server-side command palette search."""
    term = q.strip()
    if not term:
        return {"learners": [], "batches": [], "trainers": []}
    pattern = f"%{term}%"
    results: dict[str, list[dict]] = {"learners": [], "batches": [], "trainers": []}

    if current_user.role == "learner":
        return results

    if current_user.role == "admin":
        batches = (
            db.query(Batch)
            .filter(Batch.batch_name.ilike(pattern) | Batch.batch_code.ilike(pattern) | Batch.course_name.ilike(pattern))
            .limit(6)
            .all()
        )
        results["batches"] = [
            {"id": b.id, "label": b.batch_name, "subtitle": f"{b.batch_code} · {b.course_name}", "to": "/admin/batches"}
            for b in batches
        ]
        learners = (
            db.query(Learner)
            .filter(Learner.full_name.ilike(pattern) | Learner.learner_code.ilike(pattern))
            .limit(8)
            .all()
        )
        results["learners"] = [
            {"id": l.id, "label": l.full_name, "subtitle": f"{l.learner_code} · Learner 360°", "to": f"/admin/learners/{l.id}"}
            for l in learners
        ]
        trainers = (
            db.query(Trainer)
            .filter(Trainer.full_name.ilike(pattern) | Trainer.trainer_code.ilike(pattern))
            .limit(6)
            .all()
        )
        results["trainers"] = [
            {"id": t.id, "label": t.full_name, "subtitle": t.trainer_code, "to": "/admin/trainers"}
            for t in trainers
        ]
    else:
        allowed = batch_scope(db, current_user)
        if allowed:
            batches = (
                db.query(Batch)
                .filter(
                    Batch.id.in_(allowed),
                    Batch.batch_name.ilike(pattern) | Batch.batch_code.ilike(pattern) | Batch.course_name.ilike(pattern),
                )
                .limit(6)
                .all()
            )
            results["batches"] = [
                {"id": b.id, "label": b.batch_name, "subtitle": f"{b.batch_code} · {b.course_name}", "to": "/trainer/batches"}
                for b in batches
            ]
            member_ids = current_memberships(db, current_user).with_entities(LearnerBatch.learner_id)
            learners = (
                db.query(Learner)
                .filter(
                    Learner.id.in_(member_ids),
                    Learner.full_name.ilike(pattern) | Learner.learner_code.ilike(pattern),
                )
                .limit(8)
                .all()
            )
            results["learners"] = [
                {"id": l.id, "label": l.full_name, "subtitle": f"{l.learner_code} · Learner 360°", "to": f"/trainer/learners/{l.id}"}
                for l in learners
            ]

    return results

