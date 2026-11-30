"""Workspace intelligence settings, insight cache, learning paths and review dates."""
from alembic import op
import sqlalchemy as sa

revision = "0006_proactive"
down_revision = "0005_memory_completion"
branch_labels = depends_on = None


def workspace(primary=False):
    return sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"),
                     nullable=False, primary_key=primary)


def timestamps():
    return [sa.Column(key, sa.DateTime(timezone=True), nullable=False)
            for key in ("created_at", "updated_at")]


def upgrade():
    op.create_table("intelligence_controls", workspace(True),
                    *(sa.Column(key, sa.Boolean(), nullable=False)
                      for key in ("proactive", "recommendations", "learning", "personalized")),
                    sa.Column("review_days", sa.Integer(), nullable=False))
    op.create_table("insight_batches", workspace(True),
                    sa.Column("scope", sa.String(36), primary_key=True),
                    sa.Column("fingerprint", sa.String(64), nullable=False),
                    sa.Column("cards", sa.JSON(), nullable=False),
                    sa.Column("hidden", sa.JSON(), nullable=False), *timestamps())
    op.create_table("learning_paths", sa.Column("id", sa.Uuid(), primary_key=True), workspace(),
                    sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE")),
                    sa.Column("goal", sa.String(200), nullable=False),
                    sa.Column("steps", sa.JSON(), nullable=False),
                    sa.Column("started", sa.Boolean(), nullable=False), *timestamps())
    for key in ("workspace_id", "project_id"):
        op.create_index(f"ix_learning_paths_{key}", "learning_paths", [key])
    op.create_table("knowledge_reviews", sa.Column("memory_id", sa.Uuid(),
                    sa.ForeignKey("memories.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("due", sa.Date(), nullable=False), sa.Column("last_review", sa.Date()),
                    sa.Column("removed", sa.Boolean(), nullable=False))


def downgrade():
    for table in ("knowledge_reviews", "learning_paths", "insight_batches", "intelligence_controls"):
        op.drop_table(table)

