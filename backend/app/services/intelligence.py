"""Attendance Intelligence 2.0 services built strictly on the centralized Period engine.

Design principle:
- Encourage regular attendance, punctuality, and responsible leave management.
- Never compute absence allowances, bunk planning, or minimum target skip budgets.
- Every attention indicator is advisory, transparent, and explicitly explained.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Learner,
    LearnerBatch,
    LeaveApplication,
    User,
)
from app.services.access import authorized_starts, batch_scope, individual_assignment, scoped_records
from app.services.calculation import Period, dates, summarize
from app.services.common import academy_today

ADVISORY_NOTICE = (
    "Indicators shown here are transparent, management-advisory review signals calculated from "
    "recorded data using provisional academy policies. They are not official disciplinary thresholds."
)

STREAK_NOTICE = (
    "Attendance streak counts consecutive eligible working days attended (Present or Late). "
    "Approved full-day leave and academy holidays do not break your streak; unrecorded days pause it. "
    "Streak is an encouragement metric separate from official attendance percentage calculations."
)

PUNCTUALITY_NOTICE = (
    "Punctuality metrics use recorded Present and Late statuses only. "
    "Exact arrival timestamps are not collected by this system."
)

HEATMAP_LEGEND = [
    {"status": "Present", "tone": "emerald", "code": "P", "label": "Present"},
    {"status": "Late", "tone": "amber", "code": "L", "label": "Late"},
    {"status": "Absent", "tone": "red", "code": "A", "label": "Absent"},
    {"status": "On Leave", "tone": "blue", "code": "OL", "label": "Approved Leave"},
    {"status": "Holiday", "tone": "grey", "code": "H", "label": "Holiday / Off-day"},
    {"status": "Unmarked", "tone": "neutral", "code": "–", "label": "Unrecorded"},
    {"status": "Pending Leave", "tone": "azure", "code": "PL", "label": "Pending Leave"},
    {"status": "Half Day", "tone": "review", "code": "HD", "label": "Half Day (Review)"},
    {"status": "Review", "tone": "review", "code": "!", "label": "Needs Review"},
]


def _default_range(start_date: date | None, end_date: date | None, days: int = 60, today: date | None = None) -> tuple[date, date]:
    ref = today or academy_today()
    end = min(end_date, ref) if end_date else ref
    start = start_date if start_date else end - timedelta(days=days - 1)
    if end < start:
        raise HTTPException(422, "End date cannot be earlier than start date")
    if (end - start).days > 366:
        raise HTTPException(422, "Select a period of 366 days or fewer")
    return start, end


def _consecutive_absent(day_series: list[tuple[date, str]]) -> int:
    best = 0
    current = 0
    for _, status in day_series:
        if status == "Absent":
            current += 1
            best = max(best, current)
        elif status in ("Present", "Late", "On Leave"):
            current = 0
    return best


def _monthly_buckets(by_date_counts: dict[date, Counter]) -> list[dict[str, Any]]:
    monthly: dict[str, Counter] = defaultdict(Counter)
    for day, counts in by_date_counts.items():
        key = day.strftime("%Y-%m")
        monthly[key].update(counts)
    result = []
    for key in sorted(monthly):
        s = summarize(monthly[key], aggregate=True)
        attended = s["present_days"] + s["late_days"]
        on_time_rate = round(100 * s["present_days"] / attended, 2) if attended else None
        recorded = s["present_days"] + s["late_days"] + s["absent_days"] + s["approved_leave_days"]
        total_eligible = s["eligible_working_days"]
        completeness = round(100 * recorded / total_eligible, 2) if total_eligible else None
        result.append({
            "month": key,
            "label": date.fromisoformat(f"{key}-01").strftime("%b %Y"),
            **s,
            "on_time_rate": on_time_rate,
            "completeness_percentage": completeness,
        })
    return result


def _collect_learner_day_series(period: Period) -> dict[tuple[int, int], list[tuple[date, str]]]:
    """Build per-(learner_id, batch_id) chronological status series using Period's internal maps?
    Notice Period only populates self.days when learner_id is set or start == end.
    So for cohort analysis we use a lightweight scoped pass on already fetched boundaries.
    """
    return {}


def build_risk_review(
    db: Session,
    user: User,
    *,
    batch_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_absences: int = 3,
    min_consecutive_absent: int = 2,
    min_late: int = 3,
    trend_drop_points: float = 10.0,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or academy_today()
    start, end = _default_range(start_date, end_date, days=60, today=ref)
    period = Period(db, user, start, end, batch_id=batch_id, today=ref)

    # Fetch chronological statuses for exact consecutive-absence & trend-drop detection.
    # Reuse period.batches and period.holidays; strictly enforce trainer start dates and link intervals.
    pair_statuses: dict[tuple[int, int], list[tuple[date, str]]] = defaultdict(list)
    if period.batches and start <= period.through and period.members:
        scope_ids = list(period.batches.keys())
        trainer_starts_map = authorized_starts(db, user, batch_id) if user.role == "trainer" else {}
        marks_q = db.query(
            Attendance.learner_id, Attendance.batch_id, Attendance.attendance_date, Attendance.status
        ).filter(
            Attendance.batch_id.in_(scope_ids),
            Attendance.attendance_date.between(start, period.through),
        )
        leaves_q = db.query(
            LeaveApplication.learner_id,
            LeaveApplication.batch_id,
            LeaveApplication.from_date,
            LeaveApplication.to_date,
            LeaveApplication.status,
            LeaveApplication.leave_type,
        ).filter(
            LeaveApplication.batch_id.in_(scope_ids),
            LeaveApplication.status.in_(["Approved", "Pending"]),
            LeaveApplication.from_date <= period.through,
            LeaveApplication.to_date >= start,
        )
        if user.role == "trainer":
            from sqlalchemy import and_, or_
            marks_q = marks_q.filter(or_(*(
                and_(Attendance.batch_id == b, Attendance.attendance_date >= first)
                for b, first in trainer_starts_map.items()
            )))
            leaves_q = leaves_q.filter(or_(*(
                and_(LeaveApplication.batch_id == b, LeaveApplication.from_date >= first)
                for b, first in trainer_starts_map.items()
            )))
        marks = {(r.learner_id, r.batch_id, r.attendance_date): r.status for r in marks_q}
        leave_days: dict[tuple[int, int, date], str] = {}
        for row in leaves_q:
            label = (
                "Pending Leave"
                if row.status == "Pending"
                else ("Half Day" if row.leave_type == "Half Day" else "On Leave")
            )
            for d in dates(max(start, row.from_date), min(period.through, row.to_date)):
                key = (row.learner_id, row.batch_id, d)
                if label != "Pending Leave" or key not in leave_days:
                    leave_days[key] = label

        # Fetch exact assignment intervals to exclude unassigned gaps
        links_map: dict[tuple[int, int], list[tuple[date, date]]] = defaultdict(list)
        for link in db.query(LearnerBatch).filter(
            LearnerBatch.batch_id.in_(scope_ids),
            LearnerBatch.assigned_date <= period.through,
            LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= start),
        ):
            links_map[(link.learner_id, link.batch_id)].append(
                (link.assigned_date, link.end_date or period.through)
            )

        for (lid, bid), learner in period.members.items():
            batch = period.batches[bid]
            t_start = trainer_starts_map.get(bid, date.min)
            intervals = links_map.get((lid, bid), [])
            seen_days: set[date] = set()
            for a_start, a_end in intervals:
                first = max(start, learner.joining_date, batch.start_date, a_start, t_start)
                last = min(period.through, batch.end_date, a_end)
                for d in dates(first, last):
                    if d in seen_days or d.weekday() in period.non_working_weekdays or d in period.holidays:
                        continue
                    seen_days.add(d)
                    key = (lid, bid, d)
                    if key in leave_days:
                        st = leave_days[key]
                    elif key in marks:
                        st = "Review" if marks[key] == "On Leave" else marks[key]
                    else:
                        st = "Unmarked"
                    pair_statuses[(lid, bid)].append((d, st))
            pair_statuses[(lid, bid)].sort(key=lambda item: item[0])

    learners_review = []
    batch_concerns: dict[int, int] = defaultdict(int)
    for (lid, bid), learner in period.members.items():
        summary = period.summary(period.by_pair[lid, bid])
        series = pair_statuses.get((lid, bid), [])
        max_consec_absent = _consecutive_absent(series)

        # Split chronological working days into earlier and recent halves for trend check
        trend_delta = None
        if len(series) >= 6:
            mid = len(series) // 2
            first_half = summarize(st for _, st in series[:mid])
            second_half = summarize(st for _, st in series[mid:])
            if (
                first_half["attendance_percentage"] is not None
                and second_half["attendance_percentage"] is not None
                and (first_half["countable_working_days"] or 0) >= 3
                and (second_half["countable_working_days"] or 0) >= 3
            ):
                trend_delta = round(second_half["attendance_percentage"] - first_half["attendance_percentage"], 2)

        reasons: list[str] = []
        severity = "normal"

        if max_consec_absent >= min_consecutive_absent:
            reasons.append(f"{max_consec_absent} consecutive recorded absence(s)")
            severity = "high"
        if summary["absent_days"] >= min_absences:
            reasons.append(f"{summary['absent_days']} recorded absence(s) in period (advisory rule: >= {min_absences})")
            if severity != "high":
                severity = "medium"
        if summary["late_days"] >= min_late:
            reasons.append(f"{summary['late_days']} late arrival(s) in period (advisory rule: >= {min_late})")
            if severity == "normal":
                severity = "medium"
        if trend_delta is not None and trend_delta <= -abs(trend_drop_points):
            reasons.append(f"Attendance trend declined by {abs(trend_delta):.1f} pp in the second half of the period")
            if severity == "normal":
                severity = "medium"
        if summary["missing_days"] > 0:
            reasons.append(f"{summary['missing_days']} unrecorded working day(s) — verify submission completeness")
            if severity == "normal":
                severity = "low"
        if summary["half_days"] > 0 or summary["review_days"] > 0:
            reasons.append(
                f"{summary['half_days'] + summary['review_days']} day(s) awaiting policy or assignment review"
            )
            if severity == "normal":
                severity = "low"

        if reasons:
            if severity in ("high", "medium"):
                batch_concerns[bid] += 1
            learners_review.append({
                "learner_id": lid,
                "learner_code": learner.learner_code,
                "full_name": learner.full_name,
                "batch_id": bid,
                "batch_name": period.batches[bid].batch_name,
                "severity": severity,
                "reasons": reasons,
                "max_consecutive_absent": max_consec_absent,
                "trend_delta_pp": trend_delta,
                "attendance_percentage": summary["attendance_percentage"],
                "calculation_status": summary["calculation_status"],
                "present_days": summary["present_days"],
                "late_days": summary["late_days"],
                "absent_days": summary["absent_days"],
                "approved_leave_days": summary["approved_leave_days"],
                "missing_days": summary["missing_days"],
                "countable_working_days": summary["countable_working_days"],
            })

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    learners_review.sort(key=lambda r: (severity_rank.get(r["severity"], 9), -r["absent_days"], -r["late_days"]))

    batch_summary = []
    for b in period.batches_summary():
        eligible = b["eligible_working_days"]
        recorded = b["present_days"] + b["late_days"] + b["absent_days"] + b["approved_leave_days"]
        completeness = round(100 * recorded / eligible, 2) if eligible else None
        batch_summary.append({
            "batch_id": b["batch_id"],
            "batch_code": b["batch_code"],
            "batch_name": b["batch_name"],
            "learner_count": b["learner_count"],
            "attendance_percentage": b["attendance_percentage"],
            "calculation_status": b["calculation_status"],
            "completeness_percentage": completeness,
            "learners_needing_attention": batch_concerns.get(b["batch_id"], 0),
            "missing_days": b["missing_days"],
        })

    overall = period.summary(aggregate=True)
    eligible_total = overall["eligible_working_days"]
    recorded_total = (
        overall["present_days"] + overall["late_days"] + overall["absent_days"] + overall["approved_leave_days"]
    )
    return {
        "period": period.period,
        "advisory_only": True,
        "policy_notice": ADVISORY_NOTICE,
        "rules_applied": {
            "min_absences": min_absences,
            "min_consecutive_absent": min_consecutive_absent,
            "min_late": min_late,
            "trend_drop_points": trend_drop_points,
        },
        "overview": {
            "total_learners_evaluated": len({lid for lid, _ in period.members}),
            "flagged_count": len(learners_review),
            "high_priority_count": sum(1 for r in learners_review if r["severity"] == "high"),
            "medium_priority_count": sum(1 for r in learners_review if r["severity"] == "medium"),
            "data_completeness_percentage": round(100 * recorded_total / eligible_total, 2) if eligible_total else None,
            "missing_learner_days": overall["missing_days"],
        },
        "learners": learners_review,
        "batches": batch_summary,
    }


def build_heatmap(
    db: Session,
    user: User,
    *,
    batch_id: int | None = None,
    learner_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    days_count: int = 90,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or academy_today()
    start, end = _default_range(start_date, end_date, days=days_count, today=ref)

    if user.role == "learner":
        if not user.learner_profile:
            raise HTTPException(403, "Access denied")
        if learner_id is not None and learner_id != user.learner_profile.id:
            raise HTTPException(403, "Access denied")
        learner_id = user.learner_profile.id
    elif user.role == "trainer" and learner_id is not None:
        assignment = individual_assignment(db, user, learner_id)
        batch_id = assignment.batch_id

    period = Period(db, user, start, end, learner_id=learner_id, batch_id=batch_id, today=ref)

    status_to_tone = {
        "Present": "emerald",
        "Late": "amber",
        "Absent": "red",
        "On Leave": "blue",
        "Holiday": "grey",
        "Unmarked": "neutral",
        "Pending Leave": "azure",
        "Half Day": "review",
        "Review": "review",
        "Future": "future",
        "Ineligible": "ineligible",
    }

    cells = []
    for day in dates(start, end):
        is_hol = day.weekday() in period.non_working_weekdays or day in period.holidays
        hol_title = period.holidays.get(day) or ("Configured non-working day" if is_hol else None)

        if learner_id is not None:
            if day > ref:
                status, remarks = "Future", None
            elif (learner_id, day) in period.days:
                status, remarks = period.days[(learner_id, day)]
            elif is_hol:
                status, remarks = "Holiday", hol_title
            else:
                status, remarks = "Ineligible", None
            cells.append({
                "date": day.isoformat(),
                "weekday": day.strftime("%a"),
                "status": status,
                "tone": status_to_tone.get(status, "neutral"),
                "remarks": remarks,
                "holiday_title": hol_title,
                "counts": None,
                "attendance_percentage": None,
            })
        else:
            c = period.by_date[day]
            total_day = sum(c.values())
            if day > ref:
                status = "Future"
                rate = None
            elif is_hol:
                status = "Holiday"
                rate = None
            elif total_day == 0:
                status = "Ineligible"
                rate = None
            else:
                s = summarize(c, aggregate=True)
                rate = s["attendance_percentage"]
                if c["Present"] + c["Late"] + c["Absent"] + c["On Leave"] == 0 and c["Unmarked"] > 0:
                    status = "Unmarked"
                elif c["Review"] + c["Half Day"] > 0:
                    status = "Review"
                elif rate is not None and rate >= 90:
                    status = "Present"
                elif rate is not None and rate >= 70:
                    status = "Late"
                else:
                    status = "Absent"
            cells.append({
                "date": day.isoformat(),
                "weekday": day.strftime("%a"),
                "status": status,
                "tone": status_to_tone.get(status, "neutral"),
                "remarks": None,
                "holiday_title": hol_title,
                "counts": {
                    "present": c["Present"],
                    "late": c["Late"],
                    "absent": c["Absent"],
                    "on_leave": c["On Leave"],
                    "unmarked": c["Unmarked"],
                    "pending": c["Pending Leave"],
                },
                "attendance_percentage": rate,
            })

    return {
        "period": period.period,
        "scope": "learner" if learner_id is not None else ("batch" if batch_id is not None else "academy"),
        "legend": HEATMAP_LEGEND,
        "summary": period.summary(aggregate=(learner_id is None)),
        "days": cells,
    }


def _compute_streak(period: Period, learner_id: int, start: date, through: date) -> dict[str, Any]:
    """Positive streak: consecutive eligible working days Present/Late.
    Approved Leave and Holidays do NOT break the streak. Unmarked pauses without breaking.
    """
    current_streak = 0
    longest_streak = 0
    running = 0
    for day in dates(start, through):
        if day.weekday() in period.non_working_weekdays or day in period.holidays:
            continue
        info = period.days.get((learner_id, day))
        if not info:
            continue
        st = info[0]
        if st in ("Present", "Late"):
            running += 1
            longest_streak = max(longest_streak, running)
        elif st == "Absent":
            running = 0
        # On Leave, Pending Leave, Unmarked, Half Day, Review do not unfairly break the streak.
    current_streak = running
    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "note": STREAK_NOTICE,
    }


def _encouragement_message(summary: dict[str, Any], streak: int) -> str:
    rate = summary["attendance_percentage"]
    if rate is None:
        return "Your attendance journey starts once eligible scheduled classes are recorded. Keep showing up consistently!"
    if rate == 100 and summary["absent_days"] == 0:
        return "Outstanding consistency! You have attended every recorded eligible class so far."
    if streak >= 5:
        return f"Great momentum with a {streak}-day attended streak! Consistent daily participation builds strong technical skills."
    if summary["late_days"] >= 3:
        return "Thanks for showing up regularly. Arriving a few minutes early can help you get the most from each session."
    if rate >= 85:
        return "Strong attendance record. Aim to attend every upcoming scheduled class and follow the leave process when needed."
    return "Every scheduled session counts. Regular attendance and timely leave requests help your trainers support your learning."


def build_learner_360(
    db: Session,
    user: User,
    learner_id: int,
    *,
    days_count: int = 90,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or academy_today()
    active_lb = individual_assignment(db, user, learner_id)
    learner = db.query(Learner).options(joinedload(Learner.user)).filter_by(id=learner_id).first()
    if not learner:
        raise HTTPException(404, "Learner not found")

    batch_id = None
    start = learner.joining_date
    end = ref
    if user.role == "trainer":
        batch_id = active_lb.batch_id
        first = max(active_lb.assigned_date, authorized_starts(db, user, batch_id)[batch_id])
        start = max(start, first)
        end = min(end, active_lb.end_date or ref)

    # Full authorized period for summary & monthly trends
    period = Period(db, user, start, end, learner_id=learner_id, batch_id=batch_id, today=ref)
    summary = period.summary()

    # Authorized historical batch memberships
    bh_filters = [LearnerBatch.learner_id == learner_id]
    if user.role == "trainer":
        bh_filters.append(LearnerBatch.id == active_lb.id)
    memberships = [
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
        for lb, b in db.query(LearnerBatch, Batch)
        .join(Batch, LearnerBatch.batch_id == Batch.id)
        .filter(*bh_filters)
        .order_by(LearnerBatch.assigned_date.desc(), LearnerBatch.id.desc())
        .all()
    ]

    # Monthly trends from Period.by_date
    monthly = _monthly_buckets(period.by_date)

    # Scoped leave history
    leave_q = db.query(LeaveApplication).filter(LeaveApplication.learner_id == learner_id)
    if user.role == "trainer":
        leave_q = leave_q.filter(
            LeaveApplication.batch_id == batch_id,
            LeaveApplication.from_date >= start,
            LeaveApplication.to_date <= end,
        )
    leaves = [
        {
            "id": lv.id,
            "leave_type": lv.leave_type,
            "from_date": lv.from_date.isoformat(),
            "to_date": lv.to_date.isoformat(),
            "reason": lv.reason,
            "status": lv.status,
            "submitted_at": lv.submitted_at.isoformat(),
        }
        for lv in leave_q.order_by(LeaveApplication.submitted_at.desc()).limit(50).all()
    ]

    # Scoped correction audit history (visible to Admin & Trainer; learners see clean attendance remarks)
    corrections = []
    if user.role in ("admin", "trainer"):
        audit_q = (
            db.query(AttendanceAuditLog, Attendance, Batch, User)
            .join(Attendance, AttendanceAuditLog.attendance_id == Attendance.id)
            .join(Batch, Attendance.batch_id == Batch.id)
            .join(User, AttendanceAuditLog.changed_by == User.id)
            .filter(Attendance.learner_id == learner_id)
        )
        audit_q = scoped_records(audit_q, Attendance, db, user)
        for log, att, b, actor in audit_q.order_by(AttendanceAuditLog.changed_at.desc()).limit(25).all():
            corrections.append({
                "id": log.id,
                "attendance_date": att.attendance_date.isoformat(),
                "batch_name": b.batch_name,
                "old_status": log.old_status,
                "new_status": log.new_status,
                "reason": log.reason,
                "changed_by": actor.username,
                "changed_at": log.changed_at.isoformat(),
            })

    # Heatmap slice (last days_count days)
    hm_start = max(start, ref - timedelta(days=days_count - 1))
    tone_map = {
        "Present": "emerald", "Late": "amber", "Absent": "red", "On Leave": "blue",
        "Holiday": "grey", "Unmarked": "neutral", "Pending Leave": "azure",
        "Half Day": "review", "Review": "review", "Future": "future", "Ineligible": "ineligible",
    }
    heatmap_days = []
    for day in dates(hm_start, ref):
        is_hol = day.weekday() in period.non_working_weekdays or day in period.holidays
        hol_title = period.holidays.get(day) or ("Configured non-working day" if is_hol else None)
        if (learner_id, day) in period.days:
            st, rem = period.days[(learner_id, day)]
        elif is_hol:
            st, rem = "Holiday", hol_title
        else:
            st, rem = "Ineligible", None
        heatmap_days.append({
            "date": day.isoformat(),
            "weekday": day.strftime("%a"),
            "status": st,
            "tone": tone_map.get(st, "neutral"),
            "remarks": rem,
            "holiday_title": hol_title,
        })

    streak_info = _compute_streak(period, learner_id, start, ref)
    attended = summary["present_days"] + summary["late_days"]
    on_time_rate = round(100 * summary["present_days"] / attended, 2) if attended else None

    # Chronological status list for attention reasons (Admin/Trainer only)
    attention = None
    if user.role in ("admin", "trainer"):
        chronological = [
            (d, period.days[(learner_id, d)][0])
            for d in dates(start, ref)
            if (learner_id, d) in period.days and period.days[(learner_id, d)][0] != "Holiday"
        ]
        max_consec = _consecutive_absent(chronological)
        reasons = []
        if max_consec >= 2:
            reasons.append(f"{max_consec} consecutive recorded absence(s)")
        if summary["absent_days"] >= 3:
            reasons.append(f"{summary['absent_days']} total recorded absence(s)")
        if summary["late_days"] >= 3:
            reasons.append(f"{summary['late_days']} late arrival(s)")
        if summary["missing_days"] > 0:
            reasons.append(f"{summary['missing_days']} unrecorded working day(s)")
        attention = {
            "advisory_only": True,
            "needs_review": bool(reasons),
            "max_consecutive_absent": max_consec,
            "reasons": reasons,
            "notice": ADVISORY_NOTICE,
        }

    current_batch = memberships[0] if memberships and memberships[0]["is_active"] else None
    return {
        "learner": {
            "id": learner.id,
            "learner_code": learner.learner_code,
            "full_name": learner.full_name,
            "email": learner.user.email,
            "mobile": learner.mobile,
            "joining_date": learner.joining_date.isoformat(),
            "status": learner.status,
            "batch_id": current_batch["batch_id"] if current_batch else None,
            "batch_name": current_batch["batch_name"] if current_batch else "Unassigned",
            "course_name": current_batch["course_name"] if current_batch else "-",
        },
        "summary": summary,
        "punctuality": {
            "present_on_time": summary["present_days"],
            "late_days": summary["late_days"],
            "on_time_rate": on_time_rate,
            "note": PUNCTUALITY_NOTICE,
        },
        "streak": streak_info,
        "encouragement": _encouragement_message(summary, streak_info["current_streak"]),
        "batch_history": memberships,
        "monthly_trends": monthly,
        "leave_history": leaves,
        "corrections": corrections,
        "heatmap": {
            "start": hm_start.isoformat(),
            "end": ref.isoformat(),
            "legend": HEATMAP_LEGEND,
            "days": heatmap_days,
        },
        "attention": attention,
    }


def build_attendance_commitment(db: Session, user: User, *, today: date | None = None) -> dict[str, Any]:
    if user.role != "learner" or not user.learner_profile:
        raise HTTPException(403, "Learner access only")
    ref = today or academy_today()
    learner = user.learner_profile
    period = Period(db, user, learner.joining_date, ref, learner_id=learner.id, today=ref)
    summary = period.summary()
    streak = _compute_streak(period, learner.id, learner.joining_date, ref)
    monthly = _monthly_buckets(period.by_date)[-6:]
    attended = summary["present_days"] + summary["late_days"]
    on_time_rate = round(100 * summary["present_days"] / attended, 2) if attended else None

    return {
        "learner": {
            "id": learner.id,
            "learner_code": learner.learner_code,
            "full_name": learner.full_name,
        },
        "summary": summary,
        "streak": streak,
        "punctuality": {
            "on_time_days": summary["present_days"],
            "late_days": summary["late_days"],
            "on_time_rate": on_time_rate,
            "note": PUNCTUALITY_NOTICE,
        },
        "monthly_consistency": monthly,
        "encouragement": _encouragement_message(summary, streak["current_streak"]),
        "aspiration_notice": (
            "Calibo encourages aiming for 100% attendance across every eligible scheduled class. "
            "This aspiration supports your learning consistency and is not an officially confirmed disciplinary threshold. "
            "When you need time away, submit an authorized leave request in advance."
        ),
        "upcoming_classes_available": False,
        "upcoming_classes_note": "Session timetable scheduling is not currently configured; check with your trainer for upcoming session times.",
    }


def build_punctuality_intelligence(
    db: Session,
    user: User,
    *,
    batch_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or academy_today()
    start, end = _default_range(start_date, end_date, days=90, today=ref)
    period = Period(db, user, start, end, batch_id=batch_id, today=ref)
    overall = period.summary(aggregate=True)
    attended = overall["present_days"] + overall["late_days"]
    on_time_rate = round(100 * overall["present_days"] / attended, 2) if attended else None

    monthly = _monthly_buckets(period.by_date)
    improvement_pp = None
    if len(monthly) >= 2 and monthly[0]["on_time_rate"] is not None and monthly[-1]["on_time_rate"] is not None:
        improvement_pp = round(monthly[-1]["on_time_rate"] - monthly[0]["on_time_rate"], 2)

    batches = []
    for b in period.batches_summary():
        att_b = b["present_days"] + b["late_days"]
        batches.append({
            "batch_id": b["batch_id"],
            "batch_code": b["batch_code"],
            "batch_name": b["batch_name"],
            "learner_count": b["learner_count"],
            "present_days": b["present_days"],
            "late_days": b["late_days"],
            "on_time_rate": round(100 * b["present_days"] / att_b, 2) if att_b else None,
        })

    repeated_late = []
    for (lid, bid), learner in period.members.items():
        c = period.by_pair[lid, bid]
        att_l = c["Present"] + c["Late"]
        if c["Late"] >= 2:
            repeated_late.append({
                "learner_id": lid,
                "learner_code": learner.learner_code,
                "full_name": learner.full_name,
                "batch_id": bid,
                "batch_name": period.batches[bid].batch_name,
                "late_days": c["Late"],
                "present_days": c["Present"],
                "on_time_rate": round(100 * c["Present"] / att_l, 2) if att_l else None,
            })
    repeated_late.sort(key=lambda r: -r["late_days"])

    return {
        "period": period.period,
        "policy_notice": PUNCTUALITY_NOTICE,
        "overview": {
            "total_present": overall["present_days"],
            "total_late": overall["late_days"],
            "on_time_rate": on_time_rate,
            "improvement_pp": improvement_pp,
            "repeated_late_learners": len(repeated_late),
        },
        "monthly_trends": monthly,
        "batches": batches,
        "repeated_late": repeated_late,
    }


def build_batch_comparison(
    db: Session,
    user: User,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    ref = today or academy_today()
    start, end = _default_range(start_date, end_date, days=30, today=ref)
    period = Period(db, user, start, end, today=ref)

    attention_counts: dict[int, int] = defaultdict(int)
    for (lid, bid), _learner in period.members.items():
        c = period.by_pair[lid, bid]
        if c["Absent"] >= 3 or c["Late"] >= 3:
            attention_counts[bid] += 1

    rows = []
    for b in period.batches_summary():
        eligible = b["eligible_working_days"]
        recorded = b["present_days"] + b["late_days"] + b["absent_days"] + b["approved_leave_days"]
        completeness = round(100 * recorded / eligible, 2) if eligible else None
        rows.append({
            **b,
            "completeness_percentage": completeness,
            "learners_needing_attention": attention_counts.get(b["batch_id"], 0),
        })

    return {
        "period": period.period,
        "policy_notice": ADVISORY_NOTICE,
        "overall": period.summary(aggregate=True),
        "batches": rows,
    }
