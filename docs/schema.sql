-- Read-only schema verification for a separately selected development database.
-- The historical 13-table DDL is preserved in backend/migrations/baseline.sql.
-- Use Alembic 001 through 003 per docs/DATABASE_MIGRATION_GUIDE.md.
SELECT DATABASE(), VERSION(), @@session.sql_mode, @@session.time_zone;
SELECT version_num FROM alembic_version;
SELECT table_name, engine, table_collation FROM information_schema.tables
WHERE table_schema = DATABASE() ORDER BY table_name;
SELECT table_name, column_name, column_type, is_nullable, column_default, extra
FROM information_schema.columns WHERE table_schema = DATABASE()
ORDER BY table_name, ordinal_position;
SELECT table_name, constraint_name, constraint_type, enforced
FROM information_schema.table_constraints WHERE table_schema = DATABASE()
ORDER BY table_name, constraint_name;
SELECT table_name, index_name, non_unique, seq_in_index, column_name
FROM information_schema.statistics WHERE table_schema = DATABASE()
ORDER BY table_name, index_name, seq_in_index;
