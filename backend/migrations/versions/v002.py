"""Reject conflicting data before additive MySQL DDL."""
from alembic import op

revision = "002"
down_revision = "001"

checks = {
    "learner_batches": ("ck_assignment_dates", "is_active IN (0,1) AND (end_date IS NULL OR end_date >= assigned_date)"),
    "batches": ("ck_batch_dates", "end_date >= start_date"),
    "leave_applications": ("ck_leave_dates", "to_date >= from_date"),
    "attendance": ("ck_attendance_day", "attendance_date >= '1000-01-01' AND status <> ''"),
}


def upgrade():
    conn = op.get_bind()
    tests = {name: f"SELECT COUNT(*) FROM {name} WHERE NOT ({expr})" for name, (_, expr) in checks.items()}
    tests.update({
        "duplicate attendance": """SELECT COUNT(*) FROM (SELECT learner_id,batch_id,attendance_date FROM attendance
          GROUP BY learner_id,batch_id,attendance_date HAVING COUNT(*)>1) x""",
        "active duplicates": "SELECT COUNT(*) FROM (SELECT learner_id FROM learner_batches WHERE is_active GROUP BY learner_id HAVING COUNT(*)>1) x",
        "assignment overlap": """SELECT COUNT(*) FROM learner_batches a JOIN learner_batches b
          ON a.learner_id=b.learner_id AND a.id<b.id AND a.assigned_date<=COALESCE(b.end_date,'9999-12-31')
          AND b.assigned_date<=COALESCE(a.end_date,'9999-12-31')""",
        "invalid attendance leave link": """SELECT COUNT(*) FROM attendance a LEFT JOIN leave_applications l
          ON a.leave_application_id=l.id WHERE (a.status='On Leave' AND a.leave_application_id IS NULL)
          OR (a.leave_application_id IS NOT NULL AND (l.learner_id<>a.learner_id OR l.batch_id<>a.batch_id
          OR a.attendance_date NOT BETWEEN l.from_date AND l.to_date OR l.status<>'Approved' OR a.status<>'On Leave'))""",
        "approved overlap": """SELECT COUNT(*) FROM leave_applications a JOIN leave_applications b
          ON a.learner_id=b.learner_id AND a.id<b.id AND a.status='Approved' AND b.status='Approved'
          AND a.from_date<=b.to_date AND b.from_date<=a.to_date""",
        "outside membership": """SELECT COUNT(*) FROM attendance a WHERE NOT EXISTS
          (SELECT 1 FROM learner_batches b WHERE b.learner_id=a.learner_id AND b.batch_id=a.batch_id
           AND b.assigned_date<=a.attendance_date AND (b.end_date IS NULL OR b.end_date>=a.attendance_date))""",
    })
    conflicts = {name: n for name, sql in tests.items() if (n := conn.exec_driver_sql(sql).scalar())}
    if conflicts:
        raise RuntimeError(f"Remediation required. Counts: {conflicts}")
    for table, (name, expr) in checks.items():
        op.create_check_constraint(name, table, expr)
    op.execute("""ALTER TABLE learner_batches ADD COLUMN active_slot INT
        GENERATED ALWAYS AS (CASE WHEN is_active THEN 1 ELSE NULL END) VIRTUAL,
        ADD UNIQUE KEY uq_active_learner (learner_id,active_slot)""")


def downgrade():
    raise RuntimeError("Do not remove integrity protections. Restore a verified backup into a separate schema.")
