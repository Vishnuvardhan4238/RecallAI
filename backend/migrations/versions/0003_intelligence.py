"""Passage offsets, embeddings and index state."""
from alembic import op
import sqlalchemy as sa

revision = "0003_intelligence"
down_revision = "0002_document_content"
branch_labels = depends_on = None


def upgrade():
    op.add_column("documents", sa.Column("ai_status", sa.String(24), nullable=False, server_default="pending"))
    for key in ("ai_profile", "index_digest", "ai_error"):
        op.add_column("documents", sa.Column(key, sa.String(255)))
    op.create_table("document_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer()),
        sa.Column("start", sa.Integer(), nullable=False),
        sa.Column("end", sa.Integer(), nullable=False),
        sa.Column("vector", sa.LargeBinary()),
        sa.UniqueConstraint("document_id", "position"),
    )


def downgrade():
    op.drop_table("document_chunks")
    for key in ("ai_status", "ai_profile", "index_digest", "ai_error"):
        op.drop_column("documents", key)
