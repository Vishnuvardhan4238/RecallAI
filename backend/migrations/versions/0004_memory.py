"""Memory spaces and provenance."""
from alembic import op
import sqlalchemy as sa
revision = "0004_memory"
down_revision = "0003_intelligence"
branch_labels = depends_on = None

def upgrade():
    op.create_table("projects", sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False), sa.Column("description", sa.Text(), nullable=False))
    op.create_index("ix_projects_workspace_id", "projects", ["workspace_id"])
    op.create_table("memories", sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL")),
        sa.Column("category", sa.String(24), nullable=False), sa.Column("content", sa.Text(), nullable=False),
        sa.Column("subject", sa.String(160)), sa.Column("predicate", sa.String(80)), sa.Column("object", sa.String(300)),
        sa.Column("source_type", sa.String(24), nullable=False), sa.Column("source_id", sa.Uuid()),
        sa.Column("evidence", sa.Text()), sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False), sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("pinned", sa.Boolean(), nullable=False), sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("embedding", sa.LargeBinary()), sa.Column("embedding_profile", sa.String(160)),
        sa.Column("used_count", sa.Integer(), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("importance BETWEEN 0 AND 1", name="ck_memories_importance_range"),
        sa.CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_memories_confidence_range"))
    op.create_index("ix_memories_workspace_id", "memories", ["workspace_id"])
    op.create_index("ix_memories_workspace_project", "memories", ["workspace_id", "project_id"])
    op.create_table("memory_sources", sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("memory_id", sa.Uuid(), sa.ForeignKey("memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(24), nullable=False), sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("excerpt", sa.Text()),
        sa.UniqueConstraint("memory_id", "source_type", "source_id", name="uq_memory_sources_memory_id"))
    op.create_index("ix_memory_sources_memory_id", "memory_sources", ["memory_id"])
    op.create_table("memory_links", sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("from_id", sa.Uuid(), sa.ForeignKey("memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("to_id", sa.Uuid(), sa.ForeignKey("memories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relation", sa.String(30), nullable=False), sa.Column("evidence", sa.Text()),
        sa.Column("inferred", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("from_id", "to_id", "relation", name="uq_memory_links_from_id"))
    op.create_index("ix_memory_links_from_id", "memory_links", ["from_id"])
    op.create_index("ix_memory_links_to_id", "memory_links", ["to_id"])
    op.create_table("memory_settings", sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("auto_conversations", sa.Boolean(), nullable=False),
        sa.Column("auto_documents", sa.Boolean(), nullable=False),
        sa.Column("retrieval_enabled", sa.Boolean(), nullable=False))

def downgrade():
    for table in ("memory_settings", "memory_links", "memory_sources", "memories", "projects"):
        op.drop_table(table)

