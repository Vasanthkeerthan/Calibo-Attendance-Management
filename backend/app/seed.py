import secrets
from app.config import get_settings
from datetime import date, datetime, timedelta
import random
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.models import (
    Attendance,
    AttendanceAuditLog,
    Batch,
    Holiday,
    Learner,
    LearnerBatch,
    LeaveApplication,
    LeaveApproval,
    Notification,
    Trainer,
    TrainerBatch,
    User,
)
from app.security import hash_password
from app.services.common import academy_today, create_notification, ensure_default_settings, is_non_working_day


def seed_database(db: Session) -> None:
    if get_settings().app_env == "production":
        raise RuntimeError("Synthetic seeding is disabled in production")
    """Populate realistic Calibo AI Academy sample data if empty."""
    ensure_default_settings(db)
    if db.query(User).count() > 0:
        return

    today = academy_today()
    start_window = today - timedelta(days=35)

    # 1. Admin
    admin_user = User(
        username="admin",
        email="admin@calibo.ai",
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role="admin",
        is_active=True,
    )
    db.add(admin_user)
    db.flush()

    # 2. Trainers
    trainer_specs = [
        ("karthik.trainer", "karthik.trainer@calibo.ai", "TRN-001", "Karthik Reddy", "+91-9848011101"),
        ("meera.trainer", "meera.trainer@calibo.ai", "TRN-002", "Meera Nair", "+91-9848011102"),
        ("arjun.trainer", "arjun.trainer@calibo.ai", "TRN-003", "Arjun Sharma", "+91-9848011103"),
    ]
    trainers: list[Trainer] = []
    for uname, email, code, name, mobile in trainer_specs:
        u = User(
            username=uname,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role="trainer",
            is_active=True,
        )
        db.add(u)
        db.flush()
        t = Trainer(user_id=u.id, trainer_code=code, full_name=name, mobile=mobile, status="Active")
        db.add(t)
        db.flush()
        trainers.append(t)

    # 3. Batches (including exact BRD example names)
    batch_specs = [
        ("BAT-001", "DIET Path-1 Batch-1", "Applied Data Science & Python", today - timedelta(days=45), today + timedelta(days=75), "Active"),
        ("BAT-002", "DIET Path-2 Batch-1", "Full Stack AI Engineering", today - timedelta(days=40), today + timedelta(days=80), "Active"),
        ("BAT-003", "DIET Path-2 Batch-2", "Cloud & MLOps Track", today - timedelta(days=30), today + timedelta(days=90), "Active"),
        ("BAT-004", "AI Academy Batch-1", "Generative AI & LLMs", today - timedelta(days=60), today + timedelta(days=60), "Active"),
    ]
    batches: list[Batch] = []
    for code, bname, cname, sdate, edate, status in batch_specs:
        b = Batch(
            batch_code=code,
            batch_name=bname,
            course_name=cname,
            start_date=sdate,
            end_date=edate,
            status=status,
        )
        db.add(b)
        db.flush()
        batches.append(b)

    # Trainer-Batch Assignments
    tb_pairs = [
        (trainers[0].id, batches[0].id),
        (trainers[0].id, batches[3].id),
        (trainers[1].id, batches[1].id),
        (trainers[2].id, batches[2].id),
        (trainers[2].id, batches[3].id),
    ]
    for tid, bid in tb_pairs:
        start = next(b.start_date for b in batches if b.id == bid)
        db.add(TrainerBatch(trainer_id=tid, batch_id=bid, is_active=True,
                            assigned_at=datetime.combine(min(start, today), datetime.min.time())))

    # 4. Holidays
    holiday_1 = today - timedelta(days=14)
    while is_non_working_day(holiday_1, set()):
        holiday_1 -= timedelta(days=1)
    holiday_2 = today + timedelta(days=12)
    holidays = [
        Holiday(holiday_date=holiday_1, title="Calibo Tech Summit Day", description="Academy-wide annual AI conference"),
        Holiday(holiday_date=holiday_2, title="Founders Day Holiday", description="Academy non-working day"),
    ]
    for h in holidays:
        db.add(h)
    holiday_set = {h.holiday_date for h in holidays}

    # 5. Learners (20 learners distributed across 4 batches)
    learner_names = [
        ("ananya.learner", "ananya.learner@calibo.ai", "Ananya Rao"),
        ("rohan.verma", "rohan.verma@calibo.ai", "Rohan Verma"),
        ("priya.menon", "priya.menon@calibo.ai", "Priya Menon"),
        ("rahul.kumar", "rahul.kumar@calibo.ai", "Rahul Kumar"),
        ("sneha.patel", "sneha.patel@calibo.ai", "Sneha Patel"),
        ("vikram.singh", "vikram.singh@calibo.ai", "Vikram Singh"),
        ("divya.iyer", "divya.iyer@calibo.ai", "Divya Iyer"),
        ("aditya.joshi", "aditya.joshi@calibo.ai", "Aditya Joshi"),
        ("kavya.nair", "kavya.nair@calibo.ai", "Kavya Nair"),
        ("siddharth.das", "siddharth.das@calibo.ai", "Siddharth Das"),
        ("neha.kapoor", "neha.kapoor@calibo.ai", "Neha Kapoor"),
        ("pranav.kulkarni", "pranav.kulkarni@calibo.ai", "Pranav Kulkarni"),
        ("ishita.bose", "ishita.bose@calibo.ai", "Ishita Bose"),
        ("manish.gupta", "manish.gupta@calibo.ai", "Manish Gupta"),
        ("tanvi.desai", "tanvi.desai@calibo.ai", "Tanvi Desai"),
        ("nikhil.choudhary", "nikhil.choudhary@calibo.ai", "Nikhil Choudhary"),
        ("pooja.shetty", "pooja.shetty@calibo.ai", "Pooja Shetty"),
        ("surya.teja", "surya.teja@calibo.ai", "Surya Teja"),
        ("meghana.reddy", "meghana.reddy@calibo.ai", "Meghana Reddy"),
        ("varun.mishra", "varun.mishra@calibo.ai", "Varun Mishra"),
    ]
    learners: list[tuple[Learner, Batch]] = []
    for idx, (uname, email, fname) in enumerate(learner_names):
        u = User(
            username=uname,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role="learner",
            is_active=True,
        )
        db.add(u)
        db.flush()
        batch = batches[idx % len(batches)]
        lrn = Learner(
            user_id=u.id,
            learner_code=f"LRN-{idx + 1:03d}",
            full_name=fname,
            mobile=f"+91-98765{10000 + idx}",
            joining_date=batch.start_date,
            status="Active",
        )
        db.add(lrn)
        db.flush()
        db.add(
            LearnerBatch(
                learner_id=lrn.id,
                batch_id=batch.id,
                assigned_date=batch.start_date,
                is_active=True,
            )
        )
        learners.append((lrn, batch))

    db.flush()

    # 6. Leave Applications (Approved, Pending, Rejected)
    # Find two recent working days for Ananya's approved leave
    approved_day = today - timedelta(days=6)
    while is_non_working_day(approved_day, holiday_set):
        approved_day -= timedelta(days=1)

    leave_1 = LeaveApplication(
        learner_id=learners[0][0].id,
        batch_id=learners[0][1].id,
        leave_type="Full Day",
        from_date=approved_day,
        to_date=approved_day,
        reason="Family medical appointment",
        status="Approved",
    )
    db.add(leave_1)
    db.flush()
    db.add(
        LeaveApproval(
            leave_application_id=leave_1.id,
            acted_by=trainers[0].user_id,
            action="Approved",
            remarks="Approved by trainer. Take care.",
        )
    )

    pending_day = today + timedelta(days=2)
    while is_non_working_day(pending_day, holiday_set):
        pending_day += timedelta(days=1)
    leave_2 = LeaveApplication(
        learner_id=learners[0][0].id,
        batch_id=learners[0][1].id,
        leave_type="Full Day",
        from_date=pending_day,
        to_date=pending_day,
        reason="University semester exam",
        status="Pending",
    )
    db.add(leave_2)

    leave_3 = LeaveApplication(
        learner_id=learners[1][0].id,
        batch_id=learners[1][1].id,
        leave_type="Half Day",
        from_date=pending_day,
        to_date=pending_day,
        reason="Passport verification slot",
        status="Pending",
    )
    db.add(leave_3)

    past_rej_day = today - timedelta(days=10)
    while is_non_working_day(past_rej_day, holiday_set):
        past_rej_day -= timedelta(days=1)
    leave_4 = LeaveApplication(
        learner_id=learners[2][0].id,
        batch_id=learners[2][1].id,
        leave_type="Full Day",
        from_date=past_rej_day,
        to_date=past_rej_day,
        reason="Personal travel",
        status="Rejected",
    )
    db.add(leave_4)
    db.flush()
    db.add(
        LeaveApproval(
            leave_application_id=leave_4.id,
            acted_by=admin_user.id,
            action="Rejected",
            remarks="Milestone evaluation scheduled on that date.",
        )
    )

    # 7. Daily Attendance History over last 25 days (excluding today so trainer can still mark or review)
    rng = random.Random(42)
    cur = start_window
    while cur < today:
        if not is_non_working_day(cur, holiday_set):
            for idx, (lrn, batch) in enumerate(learners):
                # Find trainer for batch
                tb = db.query(TrainerBatch).filter(TrainerBatch.batch_id == batch.id).first()
                marker_user_id = trainers[0].user_id
                if tb:
                    tr = db.query(Trainer).filter(Trainer.id == tb.trainer_id).first()
                    if tr:
                        marker_user_id = tr.user_id

                if idx == 0 and cur == approved_day:
                    att = Attendance(
                        learner_id=lrn.id,
                        batch_id=batch.id,
                        attendance_date=cur,
                        status="On Leave",
                        marked_by=marker_user_id,
                        leave_application_id=leave_1.id,
                        remarks="Approved leave auto-synced",
                    )
                else:
                    roll = rng.random()
                    if roll < 0.78:
                        status_val = "Present"
                    elif roll < 0.89:
                        status_val = "Late"
                    else:
                        status_val = "Absent"
                    att = Attendance(
                        learner_id=lrn.id,
                        batch_id=batch.id,
                        attendance_date=cur,
                        status=status_val,
                        marked_by=marker_user_id,
                    )
                db.add(att)
        cur += timedelta(days=1)

    db.flush()

    # Sample Audit Log entry for demonstration
    sample_att = db.query(Attendance).first()
    if sample_att:
        db.add(
            AttendanceAuditLog(
                attendance_id=sample_att.id,
                changed_by=admin_user.id,
                old_status="Absent",
                new_status=sample_att.status,
                reason="Initial attendance verification correction",
            )
        )

    # 8. Notifications (leave approvals/rejections/submissions only - no upcoming session alerts)
    create_notification(
        db,
        learners[0].user_id if False else learners[0][0].user_id,
        "Leave Approved",
        f"Your leave application for {approved_day.isoformat()} has been approved.",
        "leave_approved",
        leave_1.id,
    )
    create_notification(
        db,
        learners[2][0].user_id,
        "Leave Rejected",
        f"Your leave application for {past_rej_day.isoformat()} was rejected. Check remarks.",
        "leave_rejected",
        leave_4.id,
    )
    create_notification(
        db,
        trainers[0].user_id,
        "New Leave Application",
        f"Ananya Rao requested Full Day leave for {pending_day.isoformat()}.",
        "leave_submitted",
        leave_2.id,
    )
    create_notification(
        db,
        admin_user.id,
        "Pending Leave Requests",
        "2 learner leave applications are awaiting review.",
        "leave_submitted",
        leave_2.id,
    )

    db.commit()


if __name__ == "__main__":
    if get_settings().app_env != "development":
        raise RuntimeError("Select development mode to seed a disposable database")
    from getpass import getpass
    admin_password = getpass("Choose a synthetic administrator password (12+ characters): ")
    if len(admin_password) < 12:
        raise ValueError("Password too short")
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    else:
        from sqlalchemy import text
        with engine.connect() as conn:
            if conn.scalar(text("SELECT version_num FROM alembic_version")) != "003":
                raise RuntimeError("Run reviewed MySQL migrations before seeding")
    with SessionLocal() as session:
        if session.query(User).first():
            raise RuntimeError("Use an empty development database")
        seed_database(session)
        session.query(User).filter_by(role="admin").one().password_hash = hash_password(admin_password)
        session.commit()
    print("Database schema created and seeded successfully.")
