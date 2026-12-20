"""Frozen Increment 1 baseline, with structural verification for existing databases."""
from alembic import op
from pathlib import Path
import re
import sqlalchemy as sa

revision = "001"
down_revision = None


def upgrade():
    conn = op.get_bind()
    ddl = (Path(__file__).parents[1] / "baseline.sql").read_text()
    tables = set(sa.inspect(conn).get_table_names()) - {"alembic_version"}
    names = set(re.findall(r"IF NOT EXISTS (\w+)", ddl))
    if not tables:
        for sql in ddl.split(";"):
            if sql.strip():
                conn.exec_driver_sql(sql)
    elif tables != names:
        raise RuntimeError("Unexpected or incomplete schema. Review before adoption.")
    inspector = sa.inspect(conn)
    for sql in ddl.split(";"):
        if not sql.strip():
            continue
        table = re.search(r"EXISTS (\w+)", sql)[1]
        actual = conn.exec_driver_sql("""SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, EXTRA
            FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name=%s""",
                                      (table,)).all()
        columns = {n: (t.replace(", ", ","), nullable == "YES", "auto_increment" in extra)
                   for n, t, nullable, extra in actual}
        expected = {}
        for n, t, tail in re.findall(r"^  (\w+) (INT|VARCHAR\(\d+\)|TINYINT\(1\)|DATE[TIME]*|TEXT|ENUM\([^)]+\))(.*)$", sql, re.M):
            expected[n] = (t.replace("ENUM", "enum").replace(", ", ",") if t.startswith("ENUM") else t.lower(),
                           "NOT NULL" not in tail and "PRIMARY KEY" not in tail, "AUTO_INCREMENT" in tail)
        pk = re.findall(r"^  (\w+) .*PRIMARY KEY", sql, re.M)
        unique = {(n,) for n in re.findall(r"^  (\w+) .* UNIQUE,?$", sql, re.M)}
        unique.update(tuple(x.split(", ")) for x in re.findall(r"UNIQUE KEY \w+ \(([^)]+)\)", sql))
        fk = {(col, target, key, rule or "RESTRICT") for col, target, key, rule in
              re.findall(r"FOREIGN KEY \((\w+)\) REFERENCES (\w+)\((\w+)\)(?: ON DELETE (CASCADE|SET NULL))?", sql)}
        links = {(f["constrained_columns"][0], f["referred_table"], f["referred_columns"][0],
                  f["options"].get("ondelete", "RESTRICT")) for f in inspector.get_foreign_keys(table)}
        indexes = inspector.get_indexes(table)
        required = {tuple(x.split(", ")) for x in re.findall(r"INDEX \w+ \(([^)]+)\)", sql)}
        if (not required.issubset({tuple(i["column_names"]) for i in indexes})
                or columns != expected or inspector.get_pk_constraint(table)["constrained_columns"] != pk
                or unique != {tuple(i["column_names"]) for i in indexes if i["unique"]}
                or fk != links or inspector.get_table_options(table).get("mysql_engine") != "InnoDB"):
            raise RuntimeError(f"Baseline mismatch in {table}. Manual review required.")
        for col, target, key, _ in fk:
            if conn.exec_driver_sql(f"SELECT 1 FROM {table} a LEFT JOIN {target} b ON a.{col}=b.{key} "
                                    f"WHERE a.{col} IS NOT NULL AND b.{key} IS NULL LIMIT 1").first():
                raise RuntimeError(f"Orphan references in {table}.{col}")


def downgrade():
    raise RuntimeError("Baseline contains business data. No destructive downgrade.")
