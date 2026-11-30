"""Record future review decisions without inferring historical outcomes."""
import sqlalchemy as sa
from alembic import op

revision = "0007_review_events"
down_revision = "0006_proactive"
branch_labels = depends_on = None


def upgrade():
    op.create_table("review_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("memory_id", sa.Uuid(), sa.ForeignKey("memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("interval_days", sa.Integer()),
        sa.Column("next_due", sa.Date()))
    op.create_index("ix_review_events_memory_date", "review_events", ["memory_id", "recorded_at"])


def downgrade():
    op.drop_table("review_events")

