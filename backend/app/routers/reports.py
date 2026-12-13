import calendar
import csv
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Attendance, Batch, Learner, LearnerBatch, LeaveApplication, User
from app.services.common import (
    compute_attendance_summary,
    get_holiday_dates,
    get_trainer_batch_ids,
    iter_working_days,
)

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])


def _check_batch_scope(db: Session, user: User, batch_id: int | None) -> list[int] | None:
    if user.role == "admin":
        return [batch_id] if batch_id is not None else None
    if user.role == "trainer":
        trainer = user.trainer_profile
        allowed = get_trainer_batch_ids(db, trainer.id) if trainer else []
        if batch_id is not None:
            if batch_id not in allowed:
                raise HTTPException(status_code=403, detail="You are not assigned to this batch")
            return [batch_id]
        return allowed
    raise HTTPException(status_code=403, detail="Access denied")


@router.get("/daily")
def daily_report(
    report_date: date,
    batch_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    _check_batch_scope(db, current_user, batch_id)
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    learner_rows = (
        db.query(Learner)
        .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
        .filter(
            LearnerBatch.batch_id == batch_id,
            LearnerBatch.assigned_date <= report_date,
            (LearnerBatch.end_date.is_(None)) | (LearnerBatch.end_date >= report_date),
        )
        .order_by(Learner.learner_code)
        .all()
    )
    att_map = {
        rec.learner_id: rec
        for rec in db.query(Attendance)
        .filter(Attendance.batch_id == batch_id, Attendance.attendance_date == report_date)
        .all()
    }

    items = []
    counts = {"Present": 0, "Absent": 0, "Late": 0, "On Leave": 0, "Unmarked": 0}
    for lrn in learner_rows:
        rec = att_map.get(lrn.id)
        st = rec.status if rec else "Unmarked"
        counts[st] = counts.get(st, 0) + 1
        items.append(
            {
                "learner_id": lrn.id,
                "learner_code": lrn.learner_code,
                "full_name": lrn.full_name,
                "status": st,
                "remarks": rec.remarks if rec else "",
            }
        )

    return {
        "batch_id": batch.id,
        "batch_name": batch.batch_name,
        "report_date": report_date.isoformat(),
        "counts": counts,
        "rows": items,
    }


@router.get("/weekly")
def weekly_report(
    start_date: date | None = None,
    batch_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    end_d = date.today() if start_date is None else (start_date + timedelta(days=6))
    start_d = (end_d - timedelta(days=6)) if start_date is None else start_date
    scoped_batches = _check_batch_scope(db, current_user, batch_id)

    holidays = get_holiday_dates(db, start_d, end_d)
    working_days = iter_working_days(start_d, end_d, holidays)

    query = (
        db.query(Attendance, Learner, Batch)
        .join(Learner, Attendance.learner_id == Learner.id)
        .join(Batch, Attendance.batch_id == Batch.id)
        .filter(Attendance.attendance_date >= start_d, Attendance.attendance_date <= end_d)
    )
    if scoped_batches is not None:
        if not scoped_batches:
            return {"start_date": start_d.isoformat(), "end_date": end_d.isoformat(), "daily_breakdown": [], "rows": []}
        query = query.filter(Attendance.batch_id.in_(scoped_batches))

    records = query.all()

    daily_map: dict[str, dict] = {}
    cur = start_d
    while cur <= end_d:
        daily_map[cur.isoformat()] = {"date": cur.isoformat(), "present": 0, "late": 0, "absent": 0, "on_leave": 0}
        cur += timedelta(days=1)

    learner_buckets: dict[int, dict] = {}
    for att, lrn, b in records:
        d_key = att.attendance_date.isoformat()
        if d_key in daily_map:
            key = att.status.lower().replace(" ", "_")
            if key in daily_map[d_key]:
                daily_map[d_key][key] += 1

        bucket = learner_buckets.setdefault(
            lrn.id,
            {"learner_id": lrn.id, "learner_code": lrn.learner_code, "full_name": lrn.full_name, "batch_name": b.batch_name, "records": []},
        )
        bucket["records"].append(att)

    rows = []
    for bucket in learner_buckets.values():
        summary = compute_attendance_summary(bucket["records"], len(working_days))
        rows.append(
            {
                "learner_id": bucket["learner_id"],
                "learner_code": bucket["learner_code"],
                "full_name": bucket["full_name"],
                "batch_name": bucket["batch_name"],
                **summary,
            }
        )

    return {
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "working_days_count": len(working_days),
        "daily_breakdown": list(daily_map.values()),
        "rows": sorted(rows, key=lambda r: r["learner_code"]),
    }


@router.get("/monthly")
def monthly_report(
    month: int,
    year: int,
    batch_id: int,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    _check_batch_scope(db, current_user, batch_id)
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    last_day = calendar.monthrange(year, month)[1]
    start_d = date(year, month, 1)
    end_d = date(year, month, last_day)
    today = date.today()
    effective_end = min(end_d, today) if (year == today.year and month == today.month) else end_d

    holidays = get_holiday_dates(db, start_d, end_d)
    working_days = iter_working_days(start_d, effective_end, holidays) if effective_end >= start_d else []

    learner_rows = (
        db.query(Learner)
        .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
        .filter(
            LearnerBatch.batch_id == batch_id,
            LearnerBatch.assigned_date <= end_d,
            (LearnerBatch.end_date.is_(None)) | (LearnerBatch.end_date >= start_d),
        )
        .order_by(Learner.learner_code)
        .all()
    )

    records = (
        db.query(Attendance)
        .filter(
            Attendance.batch_id == batch_id,
            Attendance.attendance_date >= start_d,
            Attendance.attendance_date <= end_d,
        )
        .all()
    )
    by_learner: dict[int, list[Attendance]] = {}
    for r in records:
        by_learner.setdefault(r.learner_id, []).append(r)

    rows = []
    for lrn in learner_rows:
        summary = compute_attendance_summary(by_learner.get(lrn.id, []), len(working_days))
        rows.append(
            {
                "learner_id": lrn.id,
                "learner_code": lrn.learner_code,
                "full_name": lrn.full_name,
                **summary,
            }
        )

    return {
        "batch_id": batch.id,
        "batch_name": batch.batch_name,
        "course_name": batch.course_name,
        "month": month,
        "year": year,
        "rows": rows,
    }


@router.get("/individual")
def individual_learner_report(
    learner_id: int | None = None,
    month: int | None = None,
    year: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "learner":
        if not current_user.learner_profile:
            raise HTTPException(status_code=404, detail="Learner profile not found")
        target_learner = current_user.learner_profile
    else:
        if learner_id is None:
            raise HTTPException(status_code=400, detail="learner_id is required")
        target_learner = db.query(Learner).filter(Learner.id == learner_id).first()
        if not target_learner:
            raise HTTPException(status_code=404, detail="Learner not found")

    active_lb = (
        db.query(LearnerBatch)
        .filter(LearnerBatch.learner_id == target_learner.id, LearnerBatch.is_active.is_(True))
        .first()
    )
    batch = db.query(Batch).filter(Batch.id == active_lb.batch_id).first() if active_lb else None

    if current_user.role == "trainer":
        trainer = current_user.trainer_profile
        allowed = get_trainer_batch_ids(db, trainer.id) if trainer else []
        if not batch or batch.id not in allowed:
            raise HTTPException(status_code=403, detail="You can only view learners in your assigned batches")

    today = date.today()
    if month and year:
        start_d = date(year, month, 1)
        end_d = date(year, month, calendar.monthrange(year, month)[1])
    else:
        start_d = batch.start_date if batch else target_learner.joining_date
        end_d = today

    effective_end = min(end_d, today) if end_d > today else end_d
    holidays = get_holiday_dates(db, start_d, effective_end) if effective_end >= start_d else set()
    working_days = iter_working_days(start_d, effective_end, holidays) if effective_end >= start_d else []

    records = (
        db.query(Attendance)
        .filter(
            Attendance.learner_id == target_learner.id,
            Attendance.attendance_date >= start_d,
            Attendance.attendance_date <= end_d,
        )
        .order_by(Attendance.attendance_date.desc())
        .all()
    )
    summary = compute_attendance_summary(records, len(working_days))

    leaves = (
        db.query(LeaveApplication)
        .filter(LeaveApplication.learner_id == target_learner.id)
        .order_by(LeaveApplication.submitted_at.desc())
        .all()
    )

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
        "summary": summary,
        "attendance_history": [
            {
                "date": r.attendance_date.isoformat(),
                "status": r.status,
                "remarks": r.remarks,
            }
            for r in records
        ],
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
    month: int | None = None,
    year: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    scoped = _check_batch_scope(db, current_user, None)
    query = db.query(Batch).order_by(Batch.id)
    if scoped is not None:
        if not scoped:
            return {"rows": []}
        query = query.filter(Batch.id.in_(scoped))

    today = date.today()
    if month and year:
        start_d = date(year, month, 1)
        end_d = min(date(year, month, calendar.monthrange(year, month)[1]), today)
    else:
        start_d = today - timedelta(days=30)
        end_d = today

    holidays = get_holiday_dates(db, start_d, end_d) if end_d >= start_d else set()
    rows = []
    for b in query.all():
        learner_count = db.query(LearnerBatch).filter(LearnerBatch.batch_id == b.id, LearnerBatch.is_active.is_(True)).count()
        b_start = max(b.start_date, start_d)
        working_days = iter_working_days(b_start, end_d, holidays) if end_d >= b_start else []
        recs = (
            db.query(Attendance)
            .filter(
                Attendance.batch_id == b.id,
                Attendance.attendance_date >= start_d,
                Attendance.attendance_date <= end_d,
            )
            .all()
        )
        summary = compute_attendance_summary(recs, len(working_days) * max(learner_count, 1))
        rows.append(
            {
                "batch_id": b.id,
                "batch_code": b.batch_code,
                "batch_name": b.batch_name,
                "course_name": b.course_name,
                "total_learners": learner_count,
                "total_present": summary["present_days"] + summary["late_days"],
                "total_absent": summary["absent_days"],
                "total_on_leave": summary["approved_leave_days"],
                "average_attendance_percentage": summary["attendance_percentage"],
            }
        )

    return {"rows": rows}


@router.get("/export")
def export_report(
    report_type: str,
    format: str = "xlsx",
    batch_id: int | None = None,
    report_date: date | None = None,
    start_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    learner_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    fmt = format.lower()
    if fmt not in {"xlsx", "csv"}:
        raise HTTPException(status_code=400, detail="Format must be xlsx or csv")

    headers: list[str] = []
    data_rows: list[list] = []
    filename_base = f"calibo_{report_type}_report"

    if report_type == "daily":
        if not batch_id or not report_date:
            raise HTTPException(status_code=400, detail="batch_id and report_date are required")
        res = daily_report(report_date=report_date, batch_id=batch_id, current_user=current_user, db=db)
        headers = ["Learner ID", "Learner Name", "Status", "Remarks"]
        data_rows = [[r["learner_code"], r["full_name"], r["status"], r["remarks"]] for r in res["rows"]]
        filename_base = f"daily_{res['batch_name'].replace(' ', '_')}_{report_date.isoformat()}"
    elif report_type == "weekly":
        res = weekly_report(start_date=start_date, batch_id=batch_id, current_user=current_user, db=db)
        headers = ["Learner ID", "Learner Name", "Batch", "Working Days", "Present", "Late", "Absent", "Approved Leave", "Attendance %"]
        data_rows = [
            [
                r["learner_code"],
                r["full_name"],
                r["batch_name"],
                r["total_working_days"],
                r["present_days"],
                r["late_days"],
                r["absent_days"],
                r["approved_leave_days"],
                r["attendance_percentage"],
            ]
            for r in res["rows"]
        ]
    elif report_type == "monthly":
        if not batch_id or not month or not year:
            raise HTTPException(status_code=400, detail="batch_id, month, and year are required")
        res = monthly_report(month=month, year=year, batch_id=batch_id, current_user=current_user, db=db)
        headers = ["Learner ID", "Learner Name", "Working Days", "Countable Days", "Present", "Late", "Absent", "Approved Leave", "Attendance %"]
        data_rows = [
            [
                r["learner_code"],
                r["full_name"],
                r["total_working_days"],
                r["countable_working_days"],
                r["present_days"],
                r["late_days"],
                r["absent_days"],
                r["approved_leave_days"],
                r["attendance_percentage"],
            ]
            for r in res["rows"]
        ]
        filename_base = f"monthly_{res['batch_name'].replace(' ', '_')}_{year}_{month:02d}"
    elif report_type == "batch":
        res = batch_wise_summary(month=month, year=year, current_user=current_user, db=db)
        headers = ["Batch Code", "Batch Name", "Course", "Total Learners", "Total Present", "Total Absent", "On Leave", "Avg Attendance %"]
        data_rows = [
            [
                r["batch_code"],
                r["batch_name"],
                r["course_name"],
                r["total_learners"],
                r["total_present"],
                r["total_absent"],
                r["total_on_leave"],
                r["average_attendance_percentage"],
            ]
            for r in res["rows"]
        ]
    elif report_type == "individual":
        res = individual_learner_report(learner_id=learner_id, month=month, year=year, current_user=current_user, db=db)
        headers = ["Date", "Status", "Remarks"]
        data_rows = [[r["date"], r["status"], r["remarks"] or ""] for r in res["attendance_history"]]
        filename_base = f"learner_{res['learner']['learner_code']}"
    else:
        raise HTTPException(status_code=400, detail="Unsupported report_type")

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
