import csv
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session, joinedload

from app.services.access import assignment_start, authorized_starts, batch_scope, individual_assignment
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Batch, Learner, LeaveApplication, User
from app.services.common import academy_today
from app.services.calculation import Period, dates, month_bounds, report_bounds

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])


@router.get("/daily")
def daily_report(
    report_date: date,
    batch_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    if report_date < assignment_start(db, current_user, batch_id):
        raise HTTPException(403, "Access denied")
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    period = Period(db, current_user, report_date, report_date, batch_id=batch_id)
    items = period.rows()
    for item in items:
        item["status"], item["remarks"] = period.days.get((item["learner_id"], report_date), ("Review", None))
    counts = {k: period.total[k] for k in ("Present", "Late", "Absent", "On Leave", "Unmarked",
                                           "Holiday", "Pending Leave", "Half Day", "Review")}
    return dict(batch_id=batch.id, batch_name=batch.batch_name, report_date=report_date.isoformat(),
                counts=counts, rows=items, summary=period.summary(aggregate=True))


@router.get("/weekly")
def weekly_report(
    start_date: date | None = None,
    batch_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    start = start_date or academy_today() - timedelta(days=6)
    if start > date.max - timedelta(days=6):
        raise HTTPException(422, "Week exceeds supported dates")
    end = start + timedelta(days=6)
    period = Period(db, current_user, start, end, batch_id=batch_id)
    return dict(start_date=start.isoformat(), end_date=end.isoformat(), rows=period.rows(),
                daily_breakdown=[period.daily(d) for d in dates(start, min(end, period.today))],
                summary=period.summary(aggregate=True))


@router.get("/monthly")
def monthly_report(
    month: int,
    year: int,
    batch_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    start, end = month_bounds(month, year)
    if end < assignment_start(db, current_user, batch_id):
        raise HTTPException(403, "Access denied")
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    period = Period(db, current_user, start, end, batch_id=batch_id)
    return dict(batch_id=batch.id, batch_name=batch.batch_name, course_name=batch.course_name,
                month=month, year=year, rows=period.rows(), summary=period.summary(aggregate=True))


@router.get("/individual")
def individual_learner_report(
    batch_id: int | None = None,
    learner_id: int | None = None,
    month: int | None = None,
    year: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "learner" and learner_id is None:
        learner_id = current_user.learner_profile.id
    if learner_id is None:
        raise HTTPException(400, "learner_id is required")
    active_lb = individual_assignment(db, current_user, learner_id)
    if batch_id is not None and current_user.role != "admin":
        if not active_lb or batch_id != active_lb.batch_id:
            raise HTTPException(403, "Access denied")
    target_learner = db.query(Learner).options(joinedload(Learner.user)).filter_by(id=learner_id).first()
    if not target_learner:
        raise HTTPException(404, "Learner not found")
    batch = db.get(Batch, active_lb.batch_id) if active_lb else None

    today = academy_today()
    start, end = ((target_learner.joining_date, today) if month is None and year is None
                  else month_bounds(month, year))
    leave_query = db.query(LeaveApplication).filter_by(learner_id=learner_id)
    preloaded_starts = None
    if current_user.role == "trainer":
        batch_id = active_lb.batch_id
        preloaded_starts = authorized_starts(db, current_user, batch_id)
        first = max(active_lb.assigned_date, preloaded_starts[batch_id])
        start = max(start, first)
        end = min(end, active_lb.end_date or date.max)
        leave_query = leave_query.filter(
            LeaveApplication.from_date >= first,
            LeaveApplication.to_date <= (active_lb.end_date or date.max))
    if batch_id is not None:
        leave_query = leave_query.filter(LeaveApplication.batch_id == batch_id)
    if month is not None:
        leave_query = leave_query.filter(LeaveApplication.from_date <= end, LeaveApplication.to_date >= start)
    period = Period(db, current_user, start, end, learner_id=learner_id, batch_id=batch_id, today=today,
                    preloaded_starts=preloaded_starts)
    leaves = leave_query.order_by(LeaveApplication.submitted_at.desc()).all()
    return {
        "learner": {
            "id": target_learner.id,
            "learner_code": target_learner.learner_code,
            "full_name": target_learner.full_name,
            "email": target_learner.user.email,
            "mobile": target_learner.mobile,
            "joining_date": target_learner.joining_date.isoformat(),
            "batch_name": batch.batch_name if batch else "Unassigned",
            "course_name": batch.course_name if batch else "-",
        },
        "summary": period.summary(),
        "attendance_history": period.history,
        "leave_history": [
            {
                "id": lv.id,
                "leave_type": lv.leave_type,
                "from_date": lv.from_date.isoformat(),
                "to_date": lv.to_date.isoformat(),
                "reason": lv.reason,
                "status": lv.status,
                "submitted_at": lv.submitted_at.isoformat(),
            }
            for lv in leaves
        ],
    }


@router.get("/batch-summary")
def batch_wise_summary(
    batch_id: int | None = None,
    month: int | None = None,
    year: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    start, end = report_bounds(month, year, academy_today())
    period = Period(db, current_user, start, end, batch_id=batch_id)
    return dict(rows=period.batches_summary(), summary=period.summary(aggregate=True))


@router.get("/export")
def export_report(
    report_type: str,
    format: str = "xlsx",
    search: str = "",
    batch_id: int | None = None,
    report_date: date | None = None,
    start_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    learner_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    batch_scope(db, current_user, batch_id)
    fmt = format.lower()
    if fmt not in {"xlsx", "csv"}:
        raise HTTPException(status_code=400, detail="Format must be xlsx or csv")

    args = dict(current_user=current_user, db=db, batch_id=batch_id)
    fields = [("Learner ID", "learner_code"), ("Learner Name", "full_name"), ("Batch", "batch_name")]
    if report_type == "daily":
        if not batch_id or not report_date:
            raise HTTPException(400, "Select a batch and date")
        res = daily_report(report_date=report_date, **args)
        fields += [("Status", "status"), ("Remarks", "remarks")]
    elif report_type == "weekly":
        res = weekly_report(start_date=start_date, **args)
    elif report_type == "monthly":
        if not batch_id:
            raise HTTPException(400, "Select a batch")
        res = monthly_report(month=month, year=year, **args)
    elif report_type == "batch":
        res = batch_wise_summary(month=month, year=year, **args)
        fields = [("Batch Code", "batch_code"), ("Batch Name", "batch_name"),
                  ("Course", "course_name"), ("Learners", "total_learners")]
    elif report_type == "individual":
        res = individual_learner_report(learner_id=learner_id, month=month, year=year, **args)
        fields = [("Date", "date"), ("Batch", "batch_name"), ("Status", "status"), ("Remarks", "remarks")]
    else:
        raise HTTPException(400, "Unsupported report type")
    rows = res.get("rows", res.get("attendance_history", []))
    if report_type == "individual":
        rows = [{**row, **res["summary"]} for row in rows]
    elif search.strip():
        keys = ("learner_name", "full_name", "learner_code", "batch_name", "batch_code", "status")
        rows = [r for r in rows if search.strip().lower() in
                " ".join(str(r.get(k) or "") for k in keys).lower()]
    fields += [("Working Days", "total_working_days"), ("Countable Days", "countable_working_days"),
               ("Present", "present_days"), ("Late", "late_days"), ("Absent", "absent_days"),
               ("Approved Leave", "approved_leave_days"), ("Missing", "missing_days"),
               ("Pending", "pending_days"), ("Half Day", "half_days"), ("Review", "review_days"),
               ("Attendance %", "attendance_percentage"), ("Calculation", "calculation_status")]
    headers = [heading for heading, _ in fields] + ["From", "To", "As of"]
    filename_base = f"calibo_{report_type}_report"

    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    data_rows = [[safe(row.get(key)) for _, key in fields] +
                 [row["period"][key] for key in ("start", "end", "as_of")] for row in rows]

    if fmt == "csv":
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(headers)
        writer.writerows(data_rows)
        return StreamingResponse(
            iter([out.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename_base}.csv"},
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append(headers)
    for row in data_rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename_base}.xlsx"},
    )
