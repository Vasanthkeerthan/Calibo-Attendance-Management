import calendar
import io
from datetime import date, timedelta
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.services.access import assignment_start, batch_scope, scoped_records
from app.services.transactions import lock_learners, require_interval
from app.services.sheets import read_sheet
from app.services.calculation import Period, dates, month_bounds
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
    academy_today,
    get_holiday_dates,
    get_int_setting,
    is_non_working_day,
)

router = APIRouter(prefix="/api/attendance", tags=["Attendance"])

VALID_STATUSES = {"Present", "Absent", "Late", "On Leave"}


def _assert_batch_access(db: Session, user: User, batch_id: int) -> Batch:
    batch_scope(db, user, batch_id)
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    return batch


def _dated_roster(db: Session, day: date):
    return (db.query(Learner)
            .join(LearnerBatch, LearnerBatch.learner_id == Learner.id)
            .filter(Learner.status == "Active", Learner.joining_date <= day,
                    Learner.user.has(User.is_active.is_(True)),
                    LearnerBatch.batch.has(Batch.start_date <= day),
                    LearnerBatch.batch.has(Batch.end_date >= day),
                    LearnerBatch.assigned_date <= day,
                    LearnerBatch.end_date.is_(None) | (LearnerBatch.end_date >= day)))


@router.get("/sheet")
def get_attendance_sheet(
    batch_id: int,
    attendance_date: date,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    batch = _assert_batch_access(db, current_user, batch_id)
    if attendance_date < assignment_start(db, current_user, batch_id):
        raise HTTPException(403, "Access denied")
    holiday = db.query(Holiday).filter(Holiday.holiday_date == attendance_date).first()
    is_closed = is_non_working_day(attendance_date, set())

    learner_rows = (_dated_roster(db, attendance_date).add_entity(LearnerBatch)
                    .filter(LearnerBatch.batch_id == batch_id).order_by(Learner.learner_code).all())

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
    days_diff = (academy_today() - attendance_date).days
    trainer_within_window = 0 <= days_diff <= window_days or attendance_date == academy_today()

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
                "half_day": bool(approved_leave and approved_leave.leave_type == "Half Day"),
            }
        )

    return {
        "batch_id": batch.id,
        "batch_name": batch.batch_name,
        "course_name": batch.course_name,
        "attendance_date": attendance_date.isoformat(),
        "is_non_working_day": bool(holiday or is_closed),
        "non_working_reason": holiday.title if holiday else ("Configured non-working day" if is_closed else None),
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

    if payload.attendance_date < assignment_start(db, current_user, payload.batch_id):
        raise HTTPException(403, "Access denied")
    holiday_dates = get_holiday_dates(db, payload.attendance_date, payload.attendance_date)
    if payload.attendance_date > academy_today() or is_non_working_day(payload.attendance_date, holiday_dates):
        raise HTTPException(
            status_code=400,
            detail="Choose an elapsed working day",
        )

    window_days = get_int_setting(db, "trainer_correction_window_days", 3)
    days_diff = (academy_today() - payload.attendance_date).days

    ids = [item.learner_id for item in payload.records]
    if len(ids) != len(set(ids)):
        raise HTTPException(409, "Duplicate learner in attendance submission")
    eligible = _dated_roster(db, payload.attendance_date).filter(
        LearnerBatch.batch_id == payload.batch_id, Learner.id.in_(ids))
    if eligible.distinct().count() != len(ids):
        raise HTTPException(403, "Learner unavailable for this batch and date")
    lock_learners(db, ids)
    saved = 0
    for item in payload.records:
        learner = _dated_roster(db, payload.attendance_date).filter(
            LearnerBatch.batch_id == payload.batch_id, Learner.id == item.learner_id).first()
        if not learner:
            raise HTTPException(403, "Learner unavailable for this batch and date")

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
        if approved_leave and approved_leave.leave_type == "Half Day":
            raise HTTPException(409, "Half-day attendance requires policy review")
        if current_user.role == "trainer" and target_status == "On Leave" and not approved_leave:
            raise HTTPException(403, "Leave requires an authorized decision")
        if target_status == "On Leave" and not approved_leave:
            raise HTTPException(409, "Leave requires an approved request")
        if approved_leave and target_status != "On Leave":
            if current_user.role == "trainer":
                raise HTTPException(
                    status_code=400,
                    detail=f"{learner.full_name} has an approved leave on {payload.attendance_date}. Trainers cannot overwrite approved leave.",
                )

            raise HTTPException(409, "Approved leave requires explicit review")

        if existing:
            if current_user.role == "trainer" and (days_diff < 0 or days_diff > window_days):
                raise HTTPException(
                    status_code=403,
                    detail=f"Correction window ({window_days} days) has expired for {payload.attendance_date}",
                )
            if existing.leave_application_id and (not approved_leave or existing.leave_application_id != approved_leave.id):
                raise HTTPException(409, "Leave link requires review")
            if approved_leave:
                existing.leave_application_id = approved_leave.id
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
            elif item.remarks is not None and item.remarks != existing.remarks:
                db.add(AttendanceAuditLog(
                    attendance_id=existing.id, changed_by=current_user.id,
                    old_status=existing.status, new_status=existing.status,
                    reason=item.remarks or "Attendance remarks cleared"))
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
    rec = scoped_records(db.query(Attendance), Attendance, db, current_user).filter_by(id=attendance_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Attendance record not found")

    lock_learners(db, [rec.learner_id])
    db.refresh(rec, with_for_update=True)
    _assert_batch_access(db, current_user, rec.batch_id)
    require_interval(db, rec.learner_id, rec.batch_id, rec.attendance_date, rec.attendance_date)
    approved = db.query(LeaveApplication).filter(
        LeaveApplication.learner_id == rec.learner_id, LeaveApplication.batch_id == rec.batch_id,
        LeaveApplication.status == "Approved", LeaveApplication.from_date <= rec.attendance_date,
        LeaveApplication.to_date >= rec.attendance_date).first()
    if rec.attendance_date > academy_today() or is_non_working_day(
            rec.attendance_date, get_holiday_dates(db, rec.attendance_date, rec.attendance_date)):
        raise HTTPException(409, "Choose an elapsed working day")
    if approved and (approved.leave_type != "Full Day" or payload.status != "On Leave"):
        raise HTTPException(409, "Approved leave requires explicit review")
    if rec.leave_application_id and payload.status != "On Leave":
        raise HTTPException(409, "Approved leave requires explicit review")
    if payload.status == "On Leave" and (not approved or rec.leave_application_id != approved.id):
        raise HTTPException(409, "Leave requires an approved request")

    if current_user.role == "trainer":
        window_days = get_int_setting(db, "trainer_correction_window_days", 3)
        days_diff = (academy_today() - rec.attendance_date).days
        if days_diff < 0 or days_diff > window_days:
            raise HTTPException(
                status_code=403,
                detail=f"Trainer correction window ({window_days} days) has expired",
            )

    if rec.status == payload.status and rec.remarks == payload.reason:
        return {"message": "Attendance unchanged", "id": rec.id, "status": rec.status}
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
    response: Response,
    batch_id: int | None = None,
    learner_id: int | None = None,
    attendance_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    status: str | None = None,
    search: str | None = None,
    limit: int = Query(default=500, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    paginated: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Attendance, Learner, Batch)
        .join(Learner, Attendance.learner_id == Learner.id)
        .join(Batch, Attendance.batch_id == Batch.id)
    )

    query = scoped_records(query, Attendance, db, current_user)
    if current_user.role == "learner" and learner_id not in (None, current_user.learner_profile.id):
        raise HTTPException(403, "Access denied")
    if current_user.role == "trainer":
        batch_scope(db, current_user, batch_id)

    if batch_id is not None:
        query = query.filter(Attendance.batch_id == batch_id)
    if learner_id is not None and current_user.role != "learner":
        query = query.filter(Attendance.learner_id == learner_id)
    if attendance_date is not None:
        query = query.filter(Attendance.attendance_date == attendance_date)
    if from_date is not None:
        query = query.filter(Attendance.attendance_date >= from_date)
    if to_date is not None:
        query = query.filter(Attendance.attendance_date <= to_date)
    if month is not None and year is not None:
        last_day = calendar.monthrange(year, month)[1]
        query = query.filter(
            Attendance.attendance_date >= date(year, month, 1),
            Attendance.attendance_date <= date(year, month, last_day),
        )
    if status:
        query = query.filter(Attendance.status == status)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            Learner.full_name.ilike(pattern)
            | Learner.learner_code.ilike(pattern)
            | Batch.batch_name.ilike(pattern)
        )

    total = query.count()
    rows = (
        query.order_by(Attendance.attendance_date.desc(), Learner.learner_code.asc(), Attendance.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    has_more = offset + len(rows) < total
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Has-More"] = "true" if has_more else "false"
    items = [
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
    if paginated:
        return {"items": items, "total": total, "limit": limit, "offset": offset, "has_more": has_more}
    return items


@router.get("/audit-logs")
def list_attendance_audit_logs(
    response: Response,
    batch_id: int | None = None,
    learner_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    paginated: bool = False,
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
    query = scoped_records(query, Attendance, db, current_user)
    if batch_id is not None:
        query = query.filter(Attendance.batch_id == batch_id)
    if learner_id is not None:
        query = query.filter(Attendance.learner_id == learner_id)
    if from_date is not None:
        query = query.filter(Attendance.attendance_date >= from_date)
    if to_date is not None:
        query = query.filter(Attendance.attendance_date <= to_date)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            Learner.full_name.ilike(pattern)
            | Learner.learner_code.ilike(pattern)
            | AttendanceAuditLog.reason.ilike(pattern)
            | User.username.ilike(pattern)
        )

    total = query.count()
    rows = (
        query.order_by(AttendanceAuditLog.changed_at.desc(), AttendanceAuditLog.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    has_more = offset + len(rows) < total
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Has-More"] = "true" if has_more else "false"
    items = [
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
    if paginated:
        return {"items": items, "total": total, "limit": limit, "offset": offset, "has_more": has_more}
    return items


@router.get("/import-template")
def download_attendance_import_template(_: User = Depends(require_roles("admin", "trainer"))):
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"
    ws.append(["learner_code", "batch_name", "attendance_date", "status", "remarks"])
    ws.append(["LRN-001", "DIET Path-1 Batch-1", academy_today().isoformat(), "Present", ""])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=attendance_import_template.xlsx"},
    )


@router.post("/import-preview")
async def preview_attendance_import(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    """Validate an attendance sheet without writing to the database."""
    rows = await read_sheet(file)
    allowed_batches = batch_scope(db, current_user)
    starts = {bid: assignment_start(db, current_user, bid) for bid in allowed_batches or []}
    seen = set()
    parsed_dates = []
    preview = []
    errors = []

    for idx, row in enumerate(rows, start=2):
        learner_code = row.get("learner_code", "")
        email = row.get("email", "").lower()
        batch_name = row.get("batch_name", "")
        date_str = row.get("attendance_date", "")
        status_val = row.get("status", "")
        remarks = row.get("remarks", "")

        try:
            att_date = date.fromisoformat(date_str)
            parsed_dates.append(att_date)
        except ValueError:
            errors.append({"row": idx, "message": "Invalid date (expected YYYY-MM-DD)"})
            continue
        if len(remarks) > 500:
            errors.append({"row": idx, "message": "Remarks exceed 500 characters"})
            continue
        if current_user.role == "trainer" and status_val == "On Leave":
            errors.append({"row": idx, "message": "Leave requires an authorized decision"})
            continue
        if status_val == "On Leave":
            errors.append({"row": idx, "message": "Use the leave approval workflow for On Leave"})
            continue
        if status_val not in VALID_STATUSES:
            errors.append({"row": idx, "message": f"Invalid status '{status_val}'"})
            continue

        query = (_dated_roster(db, att_date).join(Batch, Batch.id == LearnerBatch.batch_id)
                 .join(User, User.id == Learner.user_id).filter(User.is_active.is_(True))
                 .add_entity(Batch))
        if allowed_batches is not None:
            query = query.filter(Batch.id.in_([bid for bid, start in starts.items() if start <= att_date]))
        if learner_code:
            query = query.filter(Learner.learner_code == learner_code)
        if email:
            query = query.filter(User.email == email)
        if batch_name:
            query = query.filter(Batch.batch_name == batch_name)
        matches = query.limit(2).all() if (learner_code or email) and batch_name else []
        if len(matches) != 1:
            errors.append({"row": idx, "message": "Unavailable or unauthorized learner/batch"})
            continue
        learner, batch = matches[0]
        key = (learner.id, batch.id, att_date)
        if key in seen:
            errors.append({"row": idx, "message": "Duplicate attendance row in file"})
            continue
        seen.add(key)

        holidays = get_holiday_dates(db, att_date, att_date)
        if att_date > academy_today() or is_non_working_day(att_date, holidays):
            errors.append({"row": idx, "message": "Choose an elapsed working day"})
            continue
        if db.query(LeaveApplication.id).filter(
            LeaveApplication.learner_id == learner.id, LeaveApplication.batch_id == batch.id,
            LeaveApplication.status == "Approved", LeaveApplication.from_date <= att_date,
            LeaveApplication.to_date >= att_date).first():
            errors.append({"row": idx, "message": "Approved leave is protected"})
            continue
        existing = db.query(Attendance).filter(
            Attendance.learner_id == learner.id, Attendance.batch_id == batch.id, Attendance.attendance_date == att_date
        ).first()
        if existing and current_user.role == "trainer":
            window = get_int_setting(db, "trainer_correction_window_days", 3)
            if not 0 <= (academy_today() - att_date).days <= window:
                errors.append({"row": idx, "message": "Outside trainer correction period"})
                continue
        if existing and existing.leave_application_id is not None:
            errors.append({"row": idx, "message": "Protected attendance record"})
            continue

        preview.append({
            "row": idx,
            "learner_code": learner.learner_code,
            "learner_name": learner.full_name,
            "batch_name": batch.batch_name,
            "attendance_date": att_date.isoformat(),
            "status": status_val,
            "action": "Update" if existing else "Insert",
            "remarks": remarks,
        })

    return {
        "total_rows": len(rows),
        "valid_count": len(preview),
        "error_count": len(errors),
        "can_import": len(errors) == 0 and len(preview) > 0,
        "preview": preview[:50],
        "errors": errors[:50],
    }


@router.post("/import")
async def import_attendance_sheet(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    rows = await read_sheet(file)
    allowed_batches = batch_scope(db, current_user)
    staged = []
    seen = set()
    starts = {bid: assignment_start(db, current_user, bid) for bid in allowed_batches or []}
    imported = 0
    for idx, row in enumerate(rows, start=2):
        learner_code = row.get("learner_code", "")
        email = row.get("email", "").lower()
        batch_name = row.get("batch_name", "")
        date_str = row.get("attendance_date", "")
        status_val = row.get("status", "")
        remarks = row.get("remarks", "")

        try:
            att_date = date.fromisoformat(date_str)
        except ValueError:
            raise HTTPException(422, f"Row {idx}: invalid date")
        if len(remarks) > 500:
            raise HTTPException(422, f"Row {idx}: remarks exceed 500 characters")
        if current_user.role == "trainer" and status_val == "On Leave":
            raise HTTPException(403, f"Row {idx}: leave requires an authorized decision")
        if status_val not in VALID_STATUSES:
            raise HTTPException(422, f"Row {idx}: invalid status")

        query = (_dated_roster(db, att_date).join(Batch, Batch.id == LearnerBatch.batch_id)
                 .join(User, User.id == Learner.user_id).filter(User.is_active.is_(True))
                 .add_entity(Batch))
        if allowed_batches is not None:
            query = query.filter(Batch.id.in_([bid for bid, start in starts.items() if start <= att_date]))
        if learner_code:
            query = query.filter(Learner.learner_code == learner_code)
        if email:
            query = query.filter(User.email == email)
        if batch_name:
            query = query.filter(Batch.batch_name == batch_name)
        matches = query.limit(2).all() if (learner_code or email) and batch_name else []
        if len(matches) != 1:
            raise HTTPException(403, f"Row {idx}: unavailable learner or batch")
        learner, batch = matches[0]
        key = (learner.id, batch.id, att_date)
        if key in seen:
            raise HTTPException(422, f"Row {idx}: duplicate attendance")
        seen.add(key)
        staged.append((idx, learner, batch, att_date, status_val, remarks))

    holidays = get_holiday_dates(db, min(r[3] for r in staged), max(r[3] for r in staged))
    lock_learners(db, [entry[1].id for entry in staged])
    for idx, learner, batch, att_date, status_val, remarks in staged:
        require_interval(db, learner.id, batch.id, att_date, att_date)
        if att_date > academy_today() or is_non_working_day(att_date, holidays):
            raise HTTPException(409, f"Row {idx}: choose an elapsed working day")
        if db.query(LeaveApplication.id).filter(
                LeaveApplication.learner_id == learner.id, LeaveApplication.batch_id == batch.id,
                LeaveApplication.status == "Approved", LeaveApplication.from_date <= att_date,
                LeaveApplication.to_date >= att_date).first():
            raise HTTPException(409, f"Row {idx}: approved leave is protected")
        if status_val == "On Leave":
            raise HTTPException(409, "Use the leave approval workflow")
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
            if current_user.role == "trainer":
                window = get_int_setting(db, "trainer_correction_window_days", 3)
                if not 0 <= (academy_today() - att_date).days <= window:
                    raise HTTPException(403, f"Row {idx}: outside the correction period")
            if existing.leave_application_id is not None:
                raise HTTPException(403, f"Row {idx}: protected attendance")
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
    return {"imported": imported, "errors": []}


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

    today = academy_today()
    m = month if month is not None else today.month
    y = year if year is not None else today.year
    start, end = month_bounds(m, y)
    period = Period(db, current_user, start, end, learner_id=learner.id, today=today)
    colors = {"Present": "green", "Late": "yellow", "Absent": "red", "On Leave": "blue",
              "Holiday": "grey", "Pending Leave": "azure", "Half Day": "azure"}
    days = []
    for day in dates(start, end):
        label, remarks = period.days.get((learner.id, day), ("Future" if day > today else "Ineligible", None))
        title = period.holidays.get(day)
        if is_non_working_day(day, period.holidays):
            label, title = "Holiday", title or "Configured non-working day"
        days.append(dict(date=day.isoformat(), day=day.day, weekday=day.strftime("%a"),
                         status=label, color=colors.get(label, "light"), holiday_title=title, remarks=remarks))
    return dict(month=m, year=y, summary=period.summary(), days=days)
