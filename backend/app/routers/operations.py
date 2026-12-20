"""Phase 2 operational productivity APIs: submission tracker, audit & activity centre, and scoped search."""
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy import String, and_, case, cast, func, literal, or_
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
from app.services.access import authorized_starts, batch_scope, current_memberships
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
    scope = [bid for bid, start in starts.items() if start <= day] if starts is not None else batch_scope(db, current_user)

    if scope == []:
        return {"date": day.isoformat(), "is_non_working_day": non_working, "summary": {"total_batches": 0, "completed": 0, "incomplete": 0, "pending": 0}, "batches": []}

    batches_q = db.query(Batch).filter(Batch.status == "Active", Batch.start_date <= day, Batch.end_date >= day)
    if scope is not None:
        batches_q = batches_q.filter(Batch.id.in_(scope))
    batches = batches_q.order_by(Batch.batch_name.asc()).all()
    if not batches:
        return {"date": day.isoformat(), "is_non_working_day": non_working, "summary": {"total_batches": 0, "completed": 0, "incomplete": 0, "pending": 0}, "batches": []}

    bids = [b.id for b in batches]
    # Count coverage once per eligible learner, even when leave has a linked mark.
    roster = (
        db.query(LearnerBatch.batch_id, LearnerBatch.learner_id)
        .join(Learner, Learner.id == LearnerBatch.learner_id)
        .filter(
            LearnerBatch.batch_id.in_(bids),
            LearnerBatch.assigned_date <= day,
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= day),
            Learner.status == "Active", Learner.joining_date <= day,
            Learner.user.has(User.is_active.is_(True)),
        ).distinct().subquery()
    )
    r = roster.c
    coverage = (
        db.query(r.batch_id, r.learner_id, Attendance.updated_at,
                 Attendance.id.label("mark"), LeaveApplication.id.label("leave_id"))
        .outerjoin(Attendance, and_(Attendance.batch_id == r.batch_id,
                   Attendance.learner_id == r.learner_id, Attendance.attendance_date == day))
        .outerjoin(LeaveApplication, and_(
            LeaveApplication.batch_id == r.batch_id, LeaveApplication.learner_id == r.learner_id,
            LeaveApplication.status == "Approved", LeaveApplication.leave_type == "Full Day",
            LeaveApplication.from_date <= day, LeaveApplication.to_date >= day))
        .subquery()
    )
    c = coverage.c
    totals = {row[0]: row[1:] for row in db.query(
        c.batch_id, func.count(func.distinct(c.learner_id)),
        func.count(func.distinct(c.mark)), func.count(func.distinct(c.leave_id)),
        func.count(func.distinct(case((and_(c.mark.is_(None), c.leave_id.is_(None)), c.learner_id)))),
        func.max(c.updated_at),
    ).group_by(c.batch_id)}

    items = []
    counts = {"completed": 0, "incomplete": 0, "pending": 0}
    for b in batches:
        eligible, recorded, approved_leave, missing, updated = totals.get(b.id, (0, 0, 0, 0, None))
        covered = eligible - missing
        if day > academy_today():
            status = "Upcoming"
            missing = 0
        elif non_working:
            status = "Non-Working Day"
            missing = 0
        elif eligible == 0:
            status = "No Eligible Learners"
        elif missing == 0:
            status = "Completed"
            counts["completed"] += 1
        elif covered > 0:
            status = "Incomplete"
            counts["incomplete"] += 1
        else:
            status = "Pending"
            counts["pending"] += 1

        pct = round(100 * covered / eligible, 2) if eligible and not non_working and day <= academy_today() else None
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
            "last_updated_at": updated.isoformat() if updated else None,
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
    log, att = AttendanceAuditLog, Attendance
    ap, lv = LeaveApproval, LeaveApplication
    target = Learner.full_name + " (" + Learner.learner_code + ")"
    corrections = (
        db.query(literal("attendance_correction").label("kind"), log.id.label("seq"),
                 User.username.label("actor"), target.label("target"), Batch.batch_name.label("batch_name"),
                 (func.coalesce(log.old_status, "New") + " \u2192 " + log.new_status).label("action"),
                 cast(att.attendance_date, String).label("record_date"),
                 func.coalesce(log.reason, "-").label("reason"), log.changed_at.label("stamp"))
        .select_from(log).join(att, log.attendance_id == att.id)
        .join(Learner, att.learner_id == Learner.id).join(Batch, att.batch_id == Batch.id)
        .join(User, log.changed_by == User.id)
    )
    decisions = (
        db.query(literal("leave_decision"), ap.id, User.username, target, Batch.batch_name,
                 ap.action, cast(lv.from_date, String) + " to " + cast(lv.to_date, String),
                 func.coalesce(func.nullif(ap.remarks, ""), lv.reason), ap.acted_at)
        .select_from(ap).join(lv, ap.leave_application_id == lv.id)
        .join(Learner, lv.learner_id == Learner.id).join(Batch, lv.batch_id == Batch.id)
        .join(User, ap.acted_by == User.id)
    )
    feed = corrections.union_all(decisions).subquery()
    c = feed.c
    events = db.query(feed)
    if event_type:
        events = events.filter(c.kind == event_type)
    if search.strip():
        events = events.filter(or_(*(func.lower(field).contains(search.strip().lower(), autoescape=True)
                                   for field in (c.actor, c.target, c.batch_name, c.action, c.reason))))
    total = events.count()
    page_items = []
    for row in events.order_by(c.stamp.desc(), c.kind, c.seq.desc()).offset(offset).limit(limit):
        correction = row.kind == "attendance_correction"
        page_items.append({
            "event_id": f"{'att' if correction else 'lv'}-{row.seq}",
            "event_type": row.kind, "category": "Attendance" if correction else "Leave",
            "actor": row.actor, "target": row.target, "action": row.action,
            "batch_name": row.batch_name, "record_date": row.record_date,
            "reason": row.reason, "timestamp": row.stamp.isoformat(),
        })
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

