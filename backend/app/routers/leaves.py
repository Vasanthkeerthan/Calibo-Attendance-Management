from datetime import date, timedelta
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload, selectinload

from app.config import get_settings
from app.services.transactions import lock_learners, pending_for_update, require_interval
from app.services.access import scoped_records
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Learner,
    LeaveApplication,
    LeaveApproval,
    Trainer,
    TrainerBatch,
    User,
)
from app.schemas import LeaveDecisionRequest
from app.services.common import (
    academy_today,
    create_notification,
    get_bool_setting,
    get_holiday_dates,
    get_learner_active_assignment,
    get_trainer_batch_ids,
    is_non_working_day,
)

router = APIRouter(prefix="/api/leaves", tags=["Leave Management"])


def _serialize_leave(db: Session, la: LeaveApplication) -> dict:
    learner, batch = la.learner, la.batch
    approvals = [(approval, approval.actor) for approval in
                 sorted(la.approvals, key=lambda a: (a.acted_at, a.id), reverse=True)]
    latest_remark = approvals[0][0].remarks if approvals else None
    latest_actor = approvals[0][1].username if approvals else None
    return {
        "id": la.id,
        "learner_id": la.learner_id,
        "learner_code": learner.learner_code if learner else "",
        "learner_name": learner.full_name if learner else "",
        "batch_id": la.batch_id,
        "batch_name": batch.batch_name if batch else "",
        "leave_type": la.leave_type,
        "from_date": la.from_date.isoformat(),
        "to_date": la.to_date.isoformat(),
        "reason": la.reason,
        "has_attachment": bool(la.attachment_path),
        "status": la.status,
        "submitted_at": la.submitted_at.isoformat(),
        "latest_remarks": latest_remark,
        "acted_by": latest_actor,
        "approval_history": [
            {
                "id": ap.id,
                "action": ap.action,
                "remarks": ap.remarks,
                "acted_by": usr.username,
                "acted_at": ap.acted_at.isoformat(),
            }
            for ap, usr in approvals
        ],
    }


@router.post("")
async def apply_for_leave(
    leave_type: str = Form("Full Day"),
    from_date: date = Form(...),
    to_date: date = Form(...),
    reason: str = Form(...),
    attachment: UploadFile | None = File(default=None),
    current_user: User = Depends(require_roles("learner")),
    db: Session = Depends(get_db),
):
    learner = current_user.learner_profile
    if not learner or learner.status != "Active":
        raise HTTPException(status_code=403, detail="Active learner profile required")

    if leave_type not in {"Full Day", "Half Day"}:
        raise HTTPException(status_code=400, detail="Leave type must be Full Day or Half Day")
    if to_date < from_date:
        raise HTTPException(status_code=400, detail="To Date cannot be earlier than From Date")
    if len(reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="Please enter a valid leave reason")

    allow_past = get_bool_setting(db, "allow_past_date_leave", False)
    if not allow_past and from_date < academy_today():
        raise HTTPException(status_code=400, detail="Leave applications for past dates are disabled by Admin policy")

    if attachment and attachment.filename:
        data = await attachment.read(5 * 1024 * 1024 + 1)
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Attachment exceeds 5 MB limit")

    lock_learners(db, [learner.id])
    active_lb = get_learner_active_assignment(db, learner.id)
    if not active_lb:
        raise HTTPException(status_code=400, detail="You are not assigned to an active batch")

    require_interval(db, learner.id, active_lb.batch_id, from_date, to_date)
    duplicate = db.query(LeaveApplication.id).filter_by(
        learner_id=learner.id, batch_id=active_lb.batch_id, from_date=from_date,
        to_date=to_date, leave_type=leave_type, status="Pending", reason=reason.strip()).first()
    if duplicate:
        raise HTTPException(409, "This request is already pending")
    # Prevent overlap with existing Approved leaves
    overlapping = (
        db.query(LeaveApplication)
        .filter(
            LeaveApplication.learner_id == learner.id,
            LeaveApplication.status == "Approved",
            LeaveApplication.from_date <= to_date,
            LeaveApplication.to_date >= from_date,
        )
        .first()
    )
    if overlapping:
        raise HTTPException(
            status_code=400,
            detail=f"Leave dates overlap with an already approved leave ({overlapping.from_date} to {overlapping.to_date})",
        )

    attachment_rel_path = None
    if attachment and attachment.filename:
        settings = get_settings()
        leaves_dir = settings.upload_path / "leaves"
        leaves_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(attachment.filename).suffix.lower()
        safe_name = f"{uuid.uuid4().hex}{ext}"
        dest = leaves_dir / safe_name
        dest.write_bytes(data)
        attachment_rel_path = f"leaves/{safe_name}"

    la = LeaveApplication(
        learner_id=learner.id,
        batch_id=active_lb.batch_id,
        leave_type=leave_type,
        from_date=from_date,
        to_date=to_date,
        reason=reason.strip(),
        attachment_path=attachment_rel_path,
        status="Pending",
    )
    db.add(la)
    db.flush()

    # Notify assigned trainer(s) and admins
    trainer_rows = (
        db.query(Trainer)
        .join(TrainerBatch, TrainerBatch.trainer_id == Trainer.id)
        .filter(TrainerBatch.batch_id == active_lb.batch_id, TrainerBatch.is_active.is_(True))
        .all()
    )
    for tr in trainer_rows:
        create_notification(
            db,
            tr.user_id,
            "New Leave Request",
            f"{learner.full_name} applied for {leave_type} leave ({from_date} to {to_date}).",
            "leave_submitted",
            la.id,
        )
    admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True)).all()
    for adm in admins:
        create_notification(
            db,
            adm.id,
            "New Leave Request",
            f"{learner.full_name} applied for {leave_type} leave ({from_date} to {to_date}).",
            "leave_submitted",
            la.id,
        )

    db.commit()
    db.refresh(la)
    return _serialize_leave(db, la)


@router.get("")
def list_leaves(
    status: str | None = None,
    batch_id: int | None = None,
    learner_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = scoped_records(db.query(LeaveApplication), LeaveApplication, db, current_user)
    if current_user.role == "learner" and learner_id not in (None, current_user.learner_profile.id):
        raise HTTPException(403, "Access denied")

    if status:
        query = query.filter(LeaveApplication.status == status)
    if batch_id is not None:
        query = query.filter(LeaveApplication.batch_id == batch_id)
    if learner_id is not None and current_user.role != "learner":
        query = query.filter(LeaveApplication.learner_id == learner_id)
    if from_date is not None:
        query = query.filter(LeaveApplication.to_date >= from_date)
    if to_date is not None:
        query = query.filter(LeaveApplication.from_date <= to_date)

    rows = query.options(
        joinedload(LeaveApplication.learner), joinedload(LeaveApplication.batch),
        selectinload(LeaveApplication.approvals).joinedload(LeaveApproval.actor),
    ).order_by(LeaveApplication.submitted_at.desc()).all()
    return [_serialize_leave(db, la) for la in rows]


@router.get("/{leave_id}")
def get_leave_details(
    leave_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    la = scoped_records(db.query(LeaveApplication), LeaveApplication, db, current_user).filter_by(id=leave_id).first()
    if not la:
        raise HTTPException(status_code=404, detail="Leave application not found")

    return _serialize_leave(db, la)


@router.get("/{leave_id}/attachment")
def download_leave_attachment(
    leave_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    la = scoped_records(db.query(LeaveApplication), LeaveApplication, db, current_user).filter_by(id=leave_id).first()
    if not la or not la.attachment_path:
        raise HTTPException(status_code=404, detail="Attachment not found")

    root = (get_settings().upload_path / "leaves").resolve()
    file_path = (get_settings().upload_path / la.attachment_path).resolve()
    if file_path.parent != root or not file_path.is_file():
        raise HTTPException(404, "Attachment not found")
    return FileResponse(path=str(file_path), filename=file_path.name)


@router.post("/{leave_id}/decision")
def decide_leave(
    leave_id: int,
    payload: LeaveDecisionRequest,
    current_user: User = Depends(require_roles("admin", "trainer")),
    db: Session = Depends(get_db),
):
    la = pending_for_update(db, current_user, leave_id)
    if current_user.role == "trainer":
        if not get_bool_setting(db, "trainer_can_approve_leave", True):
            raise HTTPException(status_code=403, detail="Admin policy restricts leave approval to Admins only")
        trainer = current_user.trainer_profile
        if not trainer or la.batch_id not in get_trainer_batch_ids(db, trainer.id):
            raise HTTPException(status_code=403, detail="You are not assigned to this learner's batch")

    if payload.action == "Approved":
        require_interval(db, la.learner_id, la.batch_id, la.from_date, la.to_date)
        # Double-check overlap against other approved leaves
        overlap = (
            db.query(LeaveApplication)
            .filter(
                LeaveApplication.learner_id == la.learner_id,
                LeaveApplication.id != la.id,
                LeaveApplication.status == "Approved",
                LeaveApplication.from_date <= la.to_date,
                LeaveApplication.to_date >= la.from_date,
            )
            .first()
        )
        if overlap:
            raise HTTPException(status_code=409, detail="Dates overlap with another approved leave")

    la.status = payload.action
    db.add(
        LeaveApproval(
            leave_application_id=la.id,
            acted_by=current_user.id,
            action=payload.action,
            remarks=payload.remarks.strip() if payload.remarks else None,
        )
    )

    # Auto-update attendance records when Approved
    if payload.action == "Approved" and la.leave_type == "Full Day":
        holidays = get_holiday_dates(db, la.from_date, la.to_date)
        for offset in range((la.to_date - la.from_date).days + 1):
            cur = la.from_date + timedelta(days=offset)
            if not is_non_working_day(cur, holidays):
                existing = (
                    db.query(Attendance)
                    .filter(
                        Attendance.learner_id == la.learner_id,
                        Attendance.batch_id == la.batch_id,
                        Attendance.attendance_date == cur,
                    )
                    .first()
                )
                if existing:
                    db.add(AttendanceAuditLog(
                        attendance_id=existing.id, changed_by=current_user.id,
                        old_status=existing.status, new_status="On Leave",
                        reason="Approved leave synchronization"))
                    existing.status = "On Leave"
                    existing.leave_application_id = la.id
                    existing.remarks = "Approved leave auto-synced"
                else:
                    created = Attendance(
                        learner_id=la.learner_id, batch_id=la.batch_id, attendance_date=cur,
                        status="On Leave", marked_by=current_user.id, leave_application_id=la.id,
                        remarks="Approved leave auto-synced",
                    )
                    db.add(AttendanceAuditLog(
                        attendance=created, changed_by=current_user.id, old_status=None,
                        new_status="On Leave", reason="Approved leave synchronization"))

    learner = db.query(Learner).filter(Learner.id == la.learner_id).first()
    if learner:
        notif_type = "leave_approved" if payload.action == "Approved" else "leave_rejected"
        create_notification(
            db,
            learner.user_id,
            f"Leave {payload.action}",
            f"Your leave request ({la.from_date} to {la.to_date}) has been {payload.action.lower()}."
            + (f" Remarks: {payload.remarks}" if payload.remarks else ""),
            notif_type,
            la.id,
        )

    db.commit()
    db.refresh(la)
    return _serialize_leave(db, la)


@router.post("/{leave_id}/cancel")
def cancel_leave(
    leave_id: int,
    current_user: User = Depends(require_roles("learner")),
    db: Session = Depends(get_db),
):
    la = pending_for_update(db, current_user, leave_id)
    la.status = "Cancelled"
    db.add(
        LeaveApproval(
            leave_application_id=la.id,
            acted_by=current_user.id,
            action="Cancelled",
            remarks="Cancelled by learner",
        )
    )
    db.commit()
    db.refresh(la)
    return _serialize_leave(db, la)
