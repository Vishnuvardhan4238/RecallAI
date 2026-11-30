"""Store extracted document text and PDF page boundaries.

Revision ID: 0002_document_content
Revises: 0001_core
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_document_content"
down_revision = "0001_core"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("documents", sa.Column("extracted_text", sa.Text(), nullable=True))
    op.add_column("documents", sa.Column("extraction_metadata", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("documents", "extraction_metadata")
    op.drop_column("documents", "extracted_text")
