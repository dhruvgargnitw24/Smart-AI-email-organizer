from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

if TYPE_CHECKING:
    from backend.app.models.email import Email
    from backend.app.models.history import TaskEventHistory


class Task(Base):
    """Actionable task extracted from an email, gated by human-in-the-loop review."""

    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_review_status_status", "review_status", "status"),
        Index("ix_tasks_deadline", "deadline"),
    )

    task_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_email_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("emails.email_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    source_email: Mapped["Email"] = relationship("Email", back_populates="tasks")
    history_entries: Mapped[List["TaskEventHistory"]] = relationship(
        "TaskEventHistory",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
