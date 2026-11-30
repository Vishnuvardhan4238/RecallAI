from datetime import date, datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class IntelligenceControls(Base):
    __tablename__ = "intelligence_controls"
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    proactive: Mapped[bool] = mapped_column(default=True)
    recommendations: Mapped[bool] = mapped_column(default=True)
    learning: Mapped[bool] = mapped_column(default=True)
    personalized: Mapped[bool] = mapped_column(default=True)
    review_days: Mapped[int] = mapped_column(default=7)


class InsightBatch(TimestampMixin, Base):
    __tablename__ = "insight_batches"
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    scope: Mapped[str] = mapped_column(String(36), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    cards: Mapped[list] = mapped_column(JSON)
    hidden: Mapped[list] = mapped_column(JSON, default=list)


class LearningPath(IdMixin, TimestampMixin, Base):
    __tablename__ = "learning_paths"
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    goal: Mapped[str] = mapped_column(String(200))
    steps: Mapped[list] = mapped_column(JSON)
    started: Mapped[bool] = mapped_column(default=False)


class KnowledgeReview(Base):
    __tablename__ = "knowledge_reviews"
    memory_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"), primary_key=True)
    due: Mapped[date]
    last_review: Mapped[date | None]
    removed: Mapped[bool] = mapped_column(default=False)


class ReviewEvent(IdMixin, Base):
    __tablename__ = "review_events"
    __table_args__ = (Index("ix_review_events_memory_date", "memory_id", "recorded_at"),)
    memory_id: Mapped[UUID] = mapped_column(ForeignKey("memories.id", ondelete="CASCADE"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str] = mapped_column(String(16))
    interval_days: Mapped[int | None]
    next_due: Mapped[date | None]

