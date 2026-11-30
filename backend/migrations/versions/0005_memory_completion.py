"""Project associations and memory revision history."""
from alembic import op
import sqlalchemy as sa

revision = "0005_memory_completion"
down_revision = "0004_memory"
branch_labels = depends_on = None

def upgrade():
    for table in ("documents", "conversations"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL")))
        op.create_index(f"ix_{table}_project_id", table, ["project_id"])
    op.create_table("memory_revisions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("memory_id", sa.Uuid(), sa.ForeignKey("memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("reason", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_memory_revisions_memory_id", "memory_revisions", ["memory_id"])

def downgrade():
    op.drop_table("memory_revisions")
    for table in ("conversations", "documents"):
        op.drop_index(f"ix_{table}_project_id", table)
        with op.batch_alter_table(table) as batch:
            batch.drop_column("project_id")
