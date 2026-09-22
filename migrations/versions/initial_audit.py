"""Create the question ledger and query audit trail."""
from alembic import op
from sqlalchemy import Column, DateTime, Integer, String

revision = "initial_audit"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    from sqlalchemy import inspect
    existing = inspect(op.get_bind()).get_table_names()
    if "audit" not in existing:
        op.create_table("audit", Column("id", Integer, primary_key=True), Column("created_at", DateTime, nullable=False),
            Column("question", String, nullable=False), Column("sql", String), Column("backend", String, nullable=False),
            Column("status", String, nullable=False), Column("row_count", Integer, nullable=False), Column("message", String, nullable=False))
    if "questionlog" not in existing:
        op.create_table("questionlog", Column("id", Integer, primary_key=True), Column("created_at", DateTime, nullable=False),
            Column("question", String, nullable=False), Column("audience", String, nullable=False))


def downgrade():
    op.drop_table("questionlog")
    op.drop_table("audit")
