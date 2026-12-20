"""Small synthetic query probes for the isolated lab."""
from statistics import median
from time import perf_counter

import sqlalchemy as sa


def measure(conn, size, name, sql):
    plan = conn.exec_driver_sql("EXPLAIN " + sql).mappings().one()
    samples = []
    for _ in range(7):
        start = perf_counter()
        rows = conn.exec_driver_sql(sql).all()
        samples.append((perf_counter() - start) * 1000)
    print(size, name, plan["type"], plan["key"], plan["rows"], len(rows), round(median(samples), 3))


def workload(conn, size):
    conn.exec_driver_sql("SET SESSION cte_max_recursion_depth=2000")
    for table in ("users(username,email,password_hash,role)", "learners(user_id,learner_code,full_name,mobile,joining_date)"):
        fields = ("concat('u',n),concat(n,'@example.test'),'disabled','learner'" if table.startswith("users")
                  else "n,concat('L',n),'Synthetic','000','2026-01-01'")
        conn.exec_driver_sql(f"""INSERT INTO {table}
            WITH RECURSIVE nums(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM nums WHERE n<{size})
            SELECT {fields} FROM nums""")
    conn.exec_driver_sql("""INSERT INTO batches(batch_code,batch_name,course_name,start_date,end_date)
        VALUES ('B','Lab','Lab','2026-01-01','2026-12-31')""")
    conn.exec_driver_sql("""INSERT INTO learner_batches(learner_id,batch_id,assigned_date)
        SELECT id,1,'2026-01-01' FROM learners""")
    conn.exec_driver_sql("""INSERT INTO attendance(learner_id,batch_id,attendance_date,status,marked_by)
        WITH RECURSIVE days(n) AS (SELECT 0 UNION ALL SELECT n+1 FROM days WHERE n<59)
        SELECT id,1,date_add('2026-01-01',interval n day),'Present',1 FROM learners CROSS JOIN days""")
    conn.commit()
    conn.exec_driver_sql("ANALYZE TABLE attendance").all()


queries = {
    "today": "SELECT * FROM attendance WHERE attendance_date='2026-02-01'",
    "batch": "SELECT * FROM attendance WHERE batch_id=1 AND attendance_date='2026-02-01'",
    "learner": "SELECT * FROM attendance WHERE learner_id=1 ORDER BY attendance_date DESC",
    "history": "SELECT * FROM attendance ORDER BY attendance_date DESC LIMIT 500",
}
