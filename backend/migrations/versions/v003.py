"""Date-only dashboard and history access path."""
from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.create_index("ix_attendance_day", "attendance", ["attendance_date"])


def downgrade():
    op.drop_index("ix_attendance_day", table_name="attendance")
