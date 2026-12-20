from alembic import context
from sqlalchemy import create_engine
import os

config = context.config
if context.is_offline_mode():
    raise RuntimeError("Live schema verification is required")
engine = create_engine(config.attributes.get("url") or os.environ["MIGRATION_URL"], hide_parameters=True)
with engine.connect() as connection:
    if connection.dialect.name != "mysql" or connection.dialect.server_version_info < (8, 0, 16):
        raise RuntimeError("MySQL 8.0.16+ is required")
    connection.exec_driver_sql("SET SESSION time_zone='+00:00'")
    mode, fk, charset = connection.exec_driver_sql(
        "SELECT @@sql_mode,@@foreign_key_checks,@@character_set_database").one()
    if (not {"STRICT_TRANS_TABLES", "STRICT_ALL_TABLES"}.intersection(mode.split(","))
            or not fk or charset != "utf8mb4"):
        raise RuntimeError("Require strict SQL mode, foreign keys and utf8mb4")
    connection.commit()
    context.configure(connection=connection, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
