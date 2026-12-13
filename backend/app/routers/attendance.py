import calendar
import csv
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    User,
)
from app.schemas import AttendanceCorrectionRequest, AttendanceMarkBatchRequest
from app.services.common import (
    compute_attendance_summary,
    get_holiday_dates,
    get_int_setting,
    get_learner_active_assignment,
    get_trainer_batch_ids,
    is_non_working_day,
    iter_working_days,
)

router = APIRouter(prefix="/api/attendance", tags=["Attendance"])

VALID_STATUSES = {"Present", "Absent", "Late", "On Leave"}


def _assert_batch_access(db: Session, user: User, batch_id: int) -> Batch:
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    if user.role == "trainer":
        trainer = user.trainer_profile
        if not trainer or batch_id not in get_trainer_batch_ids(db, trainer.id):
            raise HTTPException(status_code=403, detail="You are not assigned to this batch")
    return batch


@router.get("/sheet")
def get_attendance_sheet(
    batch_id: int,
    attendance_date: date,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    batch = _assert_batch_access(db, current_user, batch_id)
    holiday = db.query(Holiday).filter(Holiday.holiday_date == attendance_date).first()
    is_sunday = attendance_date.weekday() == 6

    learner_rows = (
        db.query(Learner, LearnerBatch)
        .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
        .filter(
            LearnerBatch.batch_id == batch_id,
            Learner.status == "Active",
            LearnerBatch.assigned_date <= attendance_date,
            (LearnerBatch.end_date.is_(None)) | (LearnerBatch.end_date >= attendance_date),
        )
        .order_by(Learner.learner_code)
        .all()
    )

    existing_records = {
        rec.learner_id: rec
        for rec in db.query(Attendance)
        .filter(Attendance.batch_id == batch_id, Attendance.attendance_date == attendance_date)
        .all()
    }

    approved_leaves = {
        la.learner_id: la
        for la in db.query(LeaveApplication)
        .filter(
            LeaveApplication.batch_id == batch_id,
            LeaveApplication.status == "Approved",
            LeaveApplication.from_date <= attendance_date,
            LeaveApplication.to_date >= attendance_date,
        )
        .all()
    }

    window_days = get_int_setting(db, "trainer_correction_window_days", 3)
    days_diff = (date.today() - attendance_date).days
    trainer_within_window = 0 <= days_diff <= window_days or attendance_date == date.today()

    items = []
    for lrn, _lb in learner_rows:
        existing = existing_records.get(lrn.id)
        approved_leave = approved_leaves.get(lrn.id)
        locked_by_leave = approved_leave is not None or (
            existing is not None and existing.status == "On Leave" and existing.leave_application_id is not None
        )
        status_val = (
            existing.status
            if existing
            else ("On Leave" if approved_leave else "Present")
        )
        items.append(
            {
                "attendance_id": existing.id if existing else None,
                "learner_id": lrn.id,
                "learner_code": lrn.learner_code,
                "full_name": lrn.full_name,
                "status": status_val,
                "remarks": existing.remarks if existing else ("Approved leave" if approved_leave else ""),
                "already_marked": existing is not None,
                "locked_by_leave": locked_by_leave,
            }
        )

    return {
        "batch_id": batch.id,
        "batch_name": batch.batch_name,
        "course_name": batch.course_name,
        "attendance_date": attendance_date.isoformat(),
        "is_non_working_day": bool(holiday or is_sunday),
        "non_working_reason": holiday.title if holiday else ("Sunday (Non-working day)" if is_sunday else None),
        "trainer_within_window": trainer_within_window,
        "correction_window_days": window_days,
        "learners": items,
    }


@router.post("/mark")
def mark_batch_attendance(
    payload: AttendanceMarkBatchRequest,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    _assert_batch_access(db, current_user, payload.batch_id)

    holiday_dates = get_holiday_dates(db, payload.attendance_date, payload.attendance_date)
    if current_user.role == "trainer" and is_non_working_day(payload.attendance_date, holiday_dates):
        raise HTTPException(
            status_code=400,
            detail="Cannot mark attendance on a holiday or Sunday",
        )

    window_days = get_int_setting(db, "trainer_correction_window_days", 3)
    days_diff = (date.today() - payload.attendance_date).days

    saved = 0
    for item in payload.records:
        learner = db.query(Learner).filter(Learner.id == item.learner_id).first()
        if not learner or learner.status != "Active":
            raise HTTPException(status_code=400, detail=f"Learner {item.learner_id} is inactive or does not exist")

        assigned = (
            db.query(LearnerBatch)
            .filter(
                LearnerBatch.learner_id == learner.id,
                LearnerBatch.batch_id == payload.batch_id,
                LearnerBatch.assigned_date <= payload.attendance_date,
                (LearnerBatch.end_date.is_(None)) | (LearnerBatch.end_date >= payload.attendance_date),
            )
            .first()
        )
        if not assigned:
            raise HTTPException(
                status_code=400,
                detail=f"Learner {learner.full_name} is not assigned to this batch on {payload.attendance_date}",
            )

        approved_leave = (
            db.query(LeaveApplication)
            .filter(
                LeaveApplication.learner_id == learner.id,
                LeaveApplication.batch_id == payload.batch_id,
                LeaveApplication.status == "Approved",
                LeaveApplication.from_date <= payload.attendance_date,
                LeaveApplication.to_date >= payload.attendance_date,
            )
            .first()
        )

        existing = (
            db.query(Attendance)
            .filter(
                Attendance.learner_id == learner.id,
                Attendance.batch_id == payload.batch_id,
                Attendance.attendance_date == payload.attendance_date,
            )
            .first()
        )

        # Protect approved leave from casual trainer overwrite
        target_status = item.status
        if approved_leave and target_status != "On Leave":
            if current_user.role == "trainer":
                raise HTTPException(
                    status_code=400,
                    detail=f"{learner.full_name} has an approved leave on {payload.attendance_date}. Trainers cannot overwrite approved leave.",
                )

        if existing:
            if current_user.role == "trainer" and (days_diff < 0 or days_diff > window_days):
                raise HTTPException(
                    status_code=403,
                    detail=f"Correction window ({window_days} days) has expired for {payload.attendance_date}",
                )
            if existing.status != target_status:
                old_status = existing.status
                existing.status = target_status
                existing.remarks = item.remarks
                existing.marked_by = current_user.id
                db.add(
                    AttendanceAuditLog(
                        attendance_id=existing.id,
                        changed_by=current_user.id,
                        old_status=old_status,
                        new_status=target_status,
                        reason=item.remarks or "Batch attendance update",
                    )
                )
            elif item.remarks is not None:
                existing.remarks = item.remarks
        else:
            rec = Attendance(
                learner_id=learner.id,
                batch_id=payload.batch_id,
                attendance_date=payload.attendance_date,
                status="On Leave" if approved_leave and current_user.role == "trainer" else target_status,
                marked_by=current_user.id,
                leave_application_id=approved_leave.id if approved_leave else None,
                remarks=item.remarks or ("Approved leave" if approved_leave else None),
            )
            db.add(rec)
        saved += 1

    db.commit()
    return {"message": f"Attendance saved for {saved} learner(s)", "saved_count": saved}


@router.put("/{attendance_id}")
def correct_attendance(
    attendance_id: int,
    payload: AttendanceCorrectionRequest,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    rec = db.query(Attendance).filter(Attendance.id == attendance_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    _assert_batch_access(db, current_user, rec.batch_id)

    if current_user.role == "trainer":
        window_days = get_int_setting(db, "trainer_correction_window_days", 3)
        days_diff = (date.today() - rec.attendance_date).days
        if days_diff < 0 or days_diff > window_days:
            raise HTTPException(
                status_code=403,
                detail=f"Trainer correction window ({window_days} days) has expired",
            )
        if rec.status == "On Leave" and rec.leave_application_id is not None and payload.status != "On Leave":
            raise HTTPException(
                status_code=400,
                detail="Approved leave cannot be overwritten by a trainer without Admin intervention",
            )

    old_status = rec.status
    rec.status = payload.status
    rec.remarks = payload.reason
    rec.marked_by = current_user.id
    db.add(
        AttendanceAuditLog(
            attendance_id=rec.id,
            changed_by=current_user.id,
            old_status=old_status,
            new_status=payload.status,
            reason=payload.reason,
        )
    )
    db.commit()
    return {"message": "Attendance corrected and logged", "id": rec.id, "status": rec.status}


@router.get("/history")
def list_attendance_history(
    batch_id: int | None = None,
    learner_id: int | None = None,
    attendance_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    status: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Attendance, Learner, Batch)
        .join(Learner, Attendance.learner_id == Learner.id)
        .join(Batch, Attendance.batch_id == Batch.id)
    )

    if current_user.role == "learner":
        if not current_user.learner_profile:
            return []
        query = query.filter(Attendance.learner_id == current_user.learner_profile.id)
    elif current_user.role == "trainer":
        trainer = current_user.trainer_profile
        batch_ids = get_trainer_batch_ids(db, trainer.id) if trainer else []
        if not batch_ids:
            return []
        query = query.filter(Attendance.batch_id.in_(batch_ids))

    if batch_id is not None:
        query = query.filter(Attendance.batch_id == batch_id)
    if learner_id is not None and current_user.role != "learner":
        query = query.filter(Attendance.learner_id == learner_id)
    if attendance_date is not None:
        query = query.filter(Attendance.attendance_date == attendance_date)
    if month is not None and year is not None:
        last_day = calendar.monthrange(year, month)[1]
        query = query.filter(
            Attendance.attendance_date >= date(year, month, 1),
            Attendance.attendance_date <= date(year, month, last_day),
        )
    if status:
        query = query.filter(Attendance.status == status)

    rows = query.order_by(Attendance.attendance_date.desc(), Learner.learner_code.asc()).limit(500).all()
    return [
        {
            "id": att.id,
            "learner_id": lrn.id,
            "learner_code": lrn.learner_code,
            "learner_name": lrn.full_name,
            "batch_id": b.id,
            "batch_name": b.batch_name,
            "attendance_date": att.attendance_date.isoformat(),
            "status": att.status,
            "remarks": att.remarks,
            "locked_by_leave": att.leave_application_id is not None and att.status == "On Leave",
        }
        for att, lrn, b in rows
    ]


@router.get("/audit-logs")
def list_attendance_audit_logs(
    batch_id: int | None = None,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    query = (
        db.query(AttendanceAuditLog, Attendance, Learner, Batch, User)
        .join(Attendance, AttendanceAuditLog.attendance_id == Attendance.id)
        .join(Learner, Attendance.learner_id == Learner.id)
        .join(Batch, Attendance.batch_id == Batch.id)
        .join(User, AttendanceAuditLog.changed_by == User.id)
    )
    if current_user.role == "trainer":
        trainer = current_user.trainer_profile
        batch_ids = get_trainer_batch_ids(db, trainer.id) if trainer else []
        if not batch_ids:
            return []
        query = query.filter(Attendance.batch_id.in_(batch_ids))
    if batch_id is not None:
        query = query.filter(Attendance.batch_id == batch_id)

    rows = query.order_by(AttendanceAuditLog.changed_at.desc()).limit(200).all()
    return [
        {
            "id": log.id,
            "attendance_id": att.id,
            "attendance_date": att.attendance_date.isoformat(),
            "learner_code": lrn.learner_code,
            "learner_name": lrn.full_name,
            "batch_name": b.batch_name,
            "old_status": log.old_status,
            "new_status": log.new_status,
            "reason": log.reason,
            "changed_by": usr.username,
            "changed_at": log.changed_at.isoformat(),
        }
        for log, att, lrn, b, usr in rows
    ]


@router.get("/import-template")
def download_attendance_import_template(_: User = Depends(require_roles("admin", "trainer"))):
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"
    ws.append(["learner_code", "batch_name", "attendance_date", "status", "remarks"])
    ws.append(["LRN-001", "DIET Path-1 Batch-1", date.today().isoformat(), "Present", ""])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=attendance_import_template.xlsx"},
    )


@router.post("/import")
async def import_attendance_sheet(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    filename = (file.filename or "").lower()
    rows: list[dict[str, str]] = []

    if filename.endswith(".csv"):
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items()} for row in reader]
    elif filename.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(content), data_only=True)
        ws = wb.active
        headers = [str(cell.value or "").strip().lower() for cell in next(ws.iter_rows(min_row=1, max_row=1))]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not any(row):
                continue
            rows.append({headers[i]: str(row[i] or "").strip() for i in range(len(headers))})
    else:
        raise HTTPException(status_code=400, detail="Please upload a .csv or .xlsx file")

    allowed_batches = (
        set(get_trainer_batch_ids(db, current_user.trainer_profile.id))
        if current_user.role == "trainer" and current_user.trainer_profile
        else None
    )

    imported = 0
    errors: list[str] = []
    for idx, row in enumerate(rows, start=2):
        learner_code = row.get("learner_code", "")
        email = row.get("email", "").lower()
        batch_name = row.get("batch_name", "")
        date_str = row.get("attendance_date", "")[:10]
        status_val = row.get("status", "")
        remarks = row.get("remarks", "")

        learner = (
            db.query(Learner).filter(Learner.learner_code == learner_code).first()
            if learner_code
            else db.query(Learner).join(User).filter(User.email == email).first()
        )
        if not learner:
            errors.append(f"Row {idx}: Learner not found")
            continue

        batch = db.query(Batch).filter(Batch.batch_name == batch_name).first() if batch_name else None
        if not batch:
            lb = get_learner_active_assignment(db, learner.id)
            batch = db.query(Batch).filter(Batch.id == lb.batch_id).first() if lb else None
        if not batch:
            errors.append(f"Row {idx}: Batch not found")
            continue

        if allowed_batches is not None and batch.id not in allowed_batches:
            errors.append(f"Row {idx}: Not authorized for batch '{batch.batch_name}'")
            continue

        if status_val not in VALID_STATUSES:
            errors.append(f"Row {idx}: Invalid status '{status_val}'")
            continue

        try:
            att_date = date.fromisoformat(date_str)
        except ValueError:
            errors.append(f"Row {idx}: Invalid date '{date_str}'")
            continue

        existing = (
            db.query(Attendance)
            .filter(
                Attendance.learner_id == learner.id,
                Attendance.batch_id == batch.id,
                Attendance.attendance_date == att_date,
            )
            .first()
        )
        if existing:
            if existing.status == "On Leave" and existing.leave_application_id is not None and current_user.role == "trainer":
                errors.append(f"Row {idx}: Approved leave cannot be overwritten")
                continue
            if existing.status != status_val:
                old_st = existing.status
                existing.status = status_val
                existing.remarks = remarks or "Imported update"
                db.add(
                    AttendanceAuditLog(
                        attendance_id=existing.id,
                        changed_by=current_user.id,
                        old_status=old_st,
                        new_status=status_val,
                        reason="Bulk import update",
                    )
                )
        else:
            db.add(
                Attendance(
                    learner_id=learner.id,
                    batch_id=batch.id,
                    attendance_date=att_date,
                    status=status_val,
                    marked_by=current_user.id,
                    remarks=remarks or "Imported sheet",
                )
            )
        imported += 1

    db.commit()
    return {"imported": imported, "errors": errors}


@router.get("/my-calendar")
def learner_monthly_calendar(
    month: int | None = None,
    year: int | None = None,
    current_user: User = Depends(require_roles("learner")),
    db: Session = Depends(get_db),
):
    learner = current_user.learner_profile
    if not learner:
        raise HTTPException(status_code=404, detail="Learner profile not found")

    today = date.today()
    m = month or today.month
    y = year or today.year
    last_day = calendar.monthrange(y, m)[1]
    start_d = date(y, m, 1)
    end_d = date(y, m, last_day)

    holidays = {
        h.holiday_date: h.title
        for h in db.query(Holiday).filter(Holiday.holiday_date >= start_d, Holiday.holiday_date <= end_d).all()
    }
    records = (
        db.query(Attendance)
        .filter(
            Attendance.learner_id == learner.id,
            Attendance.attendance_date >= start_d,
            Attendance.attendance_date <= end_d,
        )
        .all()
    )
    rec_map = {r.attendance_date: r for r in records}

    pending_leaves = (
        db.query(LeaveApplication)
        .filter(
            LeaveApplication.learner_id == learner.id,
            LeaveApplication.status == "Pending",
            LeaveApplication.from_date <= end_d,
            LeaveApplication.to_date >= start_d,
        )
        .all()
    )

    days = []
    cur = start_d
    while cur <= end_d:
        rec = rec_map.get(cur)
        is_holiday = cur.weekday() == 6 or cur in holidays
        has_pending = any(pl.from_date <= cur <= pl.to_date for pl in pending_leaves)

        if rec:
            status_label = rec.status
        elif is_holiday:
            status_label = "Holiday"
        elif has_pending:
            status_label = "Pending Leave"
        else:
            status_label = "Unmarked"

        color_map = {
            "Present": "green",
            "Absent": "red",
            "Late": "yellow",
            "On Leave": "blue",
            "Holiday": "grey",
            "Pending Leave": "azure",
            "Unmarked": "light",
        }
        days.append(
            {
                "date": cur.isoformat(),
                "day": cur.day,
                "weekday": cur.strftime("%a"),
                "status": status_label,
                "color": color_map.get(status_label, "light"),
                "holiday_title": holidays.get(cur) or ("Sunday" if cur.weekday() == 6 else None),
                "remarks": rec.remarks if rec else None,
            }
        )
        cur += timedelta(days=1)

    holiday_set = set(holidays.keys())
    effective_end = min(end_d, today) if (y == today.year and m == today.month) else (end_d if end_d < today else start_d - timedelta(days=1))
    working_days = iter_working_days(start_d, effective_end, holiday_set) if effective_end >= start_d else []
    summary = compute_attendance_summary(records, len(working_days))

    return {
        "month": m,
        "year": y,
        "summary": summary,
        "days": days,
    }
