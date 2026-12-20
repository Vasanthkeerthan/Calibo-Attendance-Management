"""Deterministic, permission-aware Calibo Intelligent Assistant.

Uses validated backend queries and the centralized Period calculation engine.
Does NOT use external LLMs, paid APIs, or unrestricted SQL generation.
Never computes absence allowances, bunk budgets, or attendance manipulation advice.
"""
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models import Batch, LeaveApplication, User
from app.routers.operations import submission_tracker
from app.services.access import batch_scope, scoped_records
from app.services.calculation import Period, report_bounds
from app.services.common import academy_today
from app.services.intelligence import build_attendance_commitment, build_risk_review

ROLE_SUGGESTIONS = {
    "admin": [
        "What is the academy attendance summary?",
        "Which batches require attendance review?",
        "How many leave requests are pending?",
        "Which batches have not submitted attendance today?",
        "What are the attendance trends this month?",
        "Which learners have repeated recorded absences?",
    ],
    "trainer": [
        "Which batches are assigned to me?",
        "Is attendance completed for my batches today?",
        "How many authorized leave requests are pending?",
        "Which learners in my assigned batches require review?",
        "What is the attendance trend of my batches?",
    ],
    "learner": [
        "What is my current attendance?",
        "Show my attendance history summary",
        "How many days was I recorded as late?",
        "What is my leave status?",
        "How can I improve my attendance habits?",
        "When is my next scheduled class?",
    ],
}

MANIPULATION_KEYWORDS = (
    "skip",
    "bunk",
    "miss class",
    "miss classes",
    "can i miss",
    "how many classes can i",
    "minimum attendance",
    "recovery calculator",
    "manipulate",
    "fake attendance",
    "change my attendance",
    "auto approve",
)


def _reply(
    answer: str,
    *,
    source: str,
    data_period: str | None = None,
    links: list[dict[str, str]] | None = None,
    disclaimer: str = "Deterministic response generated from authorized Calibo database records.",
) -> dict[str, Any]:
    return {
        "answer": answer,
        "source": source,
        "data_period": data_period,
        "links": links or [],
        "disclaimer": disclaimer,
    }


def ask_assistant(db: Session, user: User, question: str) -> dict[str, Any]:
    q = (question or "").strip()
    q_lower = q.lower()
    today = academy_today()

    if not q:
        return _reply(
            "Please enter a question about your authorized attendance, leave, or batch status.",
            source="Input validation",
        )

    # Strict guardrail against attendance manipulation / bunk planning
    if any(kw in q_lower for kw in MANIPULATION_KEYWORDS):
        if user.role == "learner":
            return _reply(
                "Calibo AI Academy encourages attending every scheduled class regularly and on time. "
                "I cannot calculate how many classes you can skip or provide absence allowances. "
                "If you have a genuine reason for absence, please submit an advance leave request through the official Leave workflow.",
                source="Calibo Attendance Policy",
                links=[
                    {"label": "Apply for Leave", "to": "/learner/apply-leave"},
                    {"label": "My Commitment Hub", "to": "/learner/commitment"},
                ],
            )
        return _reply(
            "This assistant does not calculate absence allowances, bunk plans, or perform automatic attendance modifications. "
            "Use the authorized attendance correction and leave review workflows for any official updates.",
            source="Calibo Attendance Policy",
        )

    # --- LEARNER ---
    if user.role == "learner":
        if not user.learner_profile:
            return _reply("Your learner profile is not linked yet. Contact an administrator.", source="Profile")
        commitment = build_attendance_commitment(db, user, today=today)
        s = commitment["summary"]
        period_str = f"{s['period']['start']} to {s['period']['elapsed_through'] or s['period']['end']}"

        if "leave" in q_lower or "pending" in q_lower or "approved" in q_lower or "rejected" in q_lower:
            leaves = (
                db.query(LeaveApplication)
                .filter(LeaveApplication.learner_id == user.learner_profile.id)
                .order_by(LeaveApplication.submitted_at.desc())
                .limit(5)
                .all()
            )
            pending_cnt = sum(1 for l in leaves if l.status == "Pending")
            if not leaves:
                msg = "You have no leave applications on record."
            else:
                latest = leaves[0]
                msg = (
                    f"You have {pending_cnt} pending leave request(s) in your recent applications. "
                    f"Your latest request ({latest.leave_type}, {latest.from_date} to {latest.to_date}) is currently {latest.status}."
                )
            return _reply(
                msg,
                source="Leave Applications",
                data_period="Recent applications",
                links=[
                    {"label": "My Leave Applications", "to": "/learner/leaves"},
                    {"label": "Apply for Leave", "to": "/learner/apply-leave"},
                ],
            )

        if "late" in q_lower or "punctual" in q_lower:
            return _reply(
                f"You have been recorded as Late on {s['late_days']} day(s) and Present on time on {s['present_days']} day(s). "
                f"Your on-time rate among attended sessions is {commitment['punctuality']['on_time_rate'] if commitment['punctuality']['on_time_rate'] is not None else 'N/A'}%.",
                source="Attendance Calculation Engine",
                data_period=period_str,
                links=[{"label": "My Commitment", "to": "/learner/commitment"}],
            )

        if "history" in q_lower or "calendar" in q_lower:
            return _reply(
                f"Across {period_str}: {s['present_days']} Present, {s['late_days']} Late, {s['absent_days']} Absent, "
                f"and {s['approved_leave_days']} Approved Leave day(s) over {s['countable_working_days'] if s['countable_working_days'] is not None else 'N/A'} countable days.",
                source="Attendance Calculation Engine",
                data_period=period_str,
                links=[{"label": "Monthly Attendance Calendar", "to": "/learner/calendar"}],
            )

        if "improve" in q_lower or "habit" in q_lower or "streak" in q_lower or "tip" in q_lower:
            return _reply(
                f"Your current attended streak is {commitment['streak']['current_streak']} day(s) "
                f"(best: {commitment['streak']['longest_streak']}). {commitment['encouragement']}",
                source="Attendance Commitment",
                data_period=period_str,
                links=[{"label": "My Commitment Hub", "to": "/learner/commitment"}],
            )

        if "schedule" in q_lower or "next class" in q_lower or "upcoming" in q_lower:
            return _reply(
                commitment["upcoming_classes_note"],
                source="Schedule Availability",
                links=[{"label": "Attendance Calendar", "to": "/learner/calendar"}],
            )

        rate_txt = f"{s['attendance_percentage']}%" if s["attendance_percentage"] is not None else "N/A"
        return _reply(
            f"Your current verified attendance is {rate_txt} ({s['calculation_status']}) — "
            f"{s['attended_days']} attended out of {s['countable_working_days'] if s['countable_working_days'] is not None else 'N/A'} countable days "
            f"({s['present_days']} Present, {s['late_days']} Late, {s['absent_days']} Absent, {s['approved_leave_days']} Approved Leave).",
            source="Attendance Calculation Engine",
            data_period=period_str,
            links=[
                {"label": "My Commitment Hub", "to": "/learner/commitment"},
                {"label": "Attendance Calendar", "to": "/learner/calendar"},
            ],
        )

    # --- ADMIN & TRAINER ---
    if "leave" in q_lower or "pending" in q_lower:
        q_lv = scoped_records(db.query(LeaveApplication), LeaveApplication, db, user).filter(
            LeaveApplication.status == "Pending"
        )
        cnt = q_lv.count()
        role_prefix = "/admin" if user.role == "admin" else "/trainer"
        return _reply(
            f"There are currently {cnt} pending leave request(s) in your authorized scope.",
            source="Leave Applications",
            links=[{"label": "Review Leave Requests", "to": f"{role_prefix}/leaves?status=Pending"}],
        )

    if "submit" in q_lower or "marked" in q_lower or "complete" in q_lower or "not submitted" in q_lower:
        tr = submission_tracker(target_date=today, current_user=user, db=db)
        pending_batches = [b["batch_name"] for b in tr["batches"] if b["status"] in ("Pending", "Incomplete")]
        role_prefix = "/admin" if user.role == "admin" else "/trainer"
        if tr["is_non_working_day"]:
            msg = f"{today.isoformat()} is a configured non-working day or holiday."
        elif not pending_batches:
            msg = f"All {tr['summary']['completed']} authorized active batch(es) have completed attendance for {today.isoformat()}."
        else:
            msg = (
                f"For {today.isoformat()}: {tr['summary']['completed']} batch(es) completed, "
                f"{tr['summary']['incomplete']} incomplete, and {tr['summary']['pending']} pending. "
                f"Action needed for: {', '.join(pending_batches[:6])}."
            )
        return _reply(
            msg,
            source="Submission Tracker",
            data_period=today.isoformat(),
            links=[{"label": "Open Submission Tracker", "to": f"{role_prefix}/operations"}],
        )

    if "review" in q_lower or "risk" in q_lower or "absent" in q_lower or "concern" in q_lower or "attention" in q_lower:
        risk = build_risk_review(db, user, today=today)
        role_prefix = "/admin" if user.role == "admin" else "/trainer"
        flagged_batches = [b["batch_name"] for b in risk["batches"] if b["learners_needing_attention"] > 0]
        if not risk["learners"]:
            msg = "No learners in your authorized scope currently trigger the advisory attention rules."
        else:
            top = ", ".join(f"{l['full_name']} ({l['reasons'][0]})" for l in risk["learners"][:3])
            msg = (
                f"{risk['overview']['flagged_count']} learner(s) are flagged for advisory review "
                f"({risk['overview']['high_priority_count']} higher priority). "
                f"Affected batches: {', '.join(flagged_batches) if flagged_batches else 'See details'}. "
                f"Top signals: {top}."
            )
        return _reply(
            msg,
            source="Attendance Risk Intelligence (Advisory)",
            data_period=f"{risk['period']['start']} to {risk['period']['elapsed_through'] or risk['period']['end']}",
            links=[{"label": "Open Intelligence Hub", "to": f"{role_prefix}/intelligence"}],
        )

    if user.role == "trainer" and ("assigned" in q_lower or "my batch" in q_lower or "which batch" in q_lower):
        scope = batch_scope(db, user) or []
        batches = db.query(Batch).filter(Batch.id.in_(scope)).all() if scope else []
        names = ", ".join(f"{b.batch_name} ({b.status})" for b in batches) or "No assigned batches"
        return _reply(
            f"You are currently assigned to {len(batches)} batch(es): {names}.",
            source="Trainer Batch Assignments",
            links=[{"label": "My Assigned Batches", "to": "/trainer/batches"}],
        )

    # Default / summary / trend for Admin or Trainer
    start, end = report_bounds(today.month, today.year, today)
    period = Period(db, user, start, end, today=today)
    s = period.summary(aggregate=True)
    rate_txt = f"{s['attendance_percentage']}%" if s["attendance_percentage"] is not None else "N/A"
    role_prefix = "/admin" if user.role == "admin" else "/trainer"
    return _reply(
        f"Month-to-date authorized attendance summary ({s['period']['start']} to {s['period']['elapsed_through'] or s['period']['end']}): "
        f"{rate_txt} ({s['calculation_status']}) across {len(period.batches)} batch(es) — "
        f"{s['present_days']} Present, {s['late_days']} Late, {s['absent_days']} Absent, "
        f"{s['approved_leave_days']} Approved Leave, and {s['missing_days']} unrecorded learner-days.",
        source="Attendance Calculation Engine",
        data_period=f"{s['period']['start']} to {s['period']['elapsed_through'] or s['period']['end']}",
        links=[
            {"label": "Intelligence Hub", "to": f"{role_prefix}/intelligence"},
            {"label": "Reports", "to": f"{role_prefix}/reports"},
        ],
    )
