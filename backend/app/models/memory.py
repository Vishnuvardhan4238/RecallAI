from datetime import datetime
from uuid import UUID
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, JSON, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base, IdMixin, TimestampMixin

class Project(IdMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")

class Memory(IdMixin, TimestampMixin, Base):
    __tablename__ = "memories"
    __table_args__ = (CheckConstraint("importance BETWEEN 0 AND 1", name="importance_range"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_range"),
        Index("ix_memories_workspace_project", "workspace_id", "project_id"),)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    category: Mapped[str] = mapped_column(String(24))
    content: Mapped[str] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(String(160))
    predicate: Mapped[str | None] = mapped_column(String(80))
    object: Mapped[str | None] = mapped_column(String(300))
    source_type: Mapped[str] = mapped_column(String(24))
    source_id: Mapped[UUID | None] = mapped_column()
    evidence: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    importance: Mapped[float] = mapped_column(Float, default=0.5)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    embedding_profile: Mapped[str | None] = mapped_column(String(160))
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

class MemorySource(IdMixin, Base):
    __tablename__ = "memory_sources"
    __table_args__ = (UniqueConstraint("memory_id", "source_type", "source_id"),)
    memory_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(24))
    source_id: Mapped[UUID] = mapped_column()
    excerpt: Mapped[str | None] = mapped_column(Text)

class MemoryLink(IdMixin, Base):
    __tablename__ = "memory_links"
    __table_args__ = (UniqueConstraint("from_id", "to_id", "relation"),)
    from_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    to_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    relation: Mapped[str] = mapped_column(String(30))
    evidence: Mapped[str | None] = mapped_column(Text)
    inferred: Mapped[bool] = mapped_column(Boolean, default=False)

class MemorySettings(Base):
    __tablename__ = "memory_settings"
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    auto_conversations: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_documents: Mapped[bool] = mapped_column(Boolean, default=False)
    retrieval_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

class MemoryRevision(IdMixin, Base):
    __tablename__ = "memory_revisions"
    memory_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), index=True)
    content: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
