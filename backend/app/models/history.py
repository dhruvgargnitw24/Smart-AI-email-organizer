from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

if TYPE_CHECKING:
    from backend.app.models.email import Email
    from backend.app.models.event import Event
    from backend.app.models.task import Task

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class TaskEventHistory(Base):
    """Audit trail for thread-aware updates and human review changes on tasks/events."""

    __tablename__ = "task_event_history"
    __table_args__ = (
        CheckConstraint(
            "(task_id IS NOT NULL AND event_id IS NULL) OR "
            "(task_id IS NULL AND event_id IS NOT NULL)",
            name="ck_history_exactly_one_target",
        ),
    )

    history_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(16), nullable=False)
    task_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("tasks.task_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    event_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("events.event_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    source_email_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("emails.email_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    old_value: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    new_value: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    task: Mapped[Optional["Task"]] = relationship("Task", back_populates="history_entries")
    event: Mapped[Optional["Event"]] = relationship("Event", back_populates="history_entries")
    source_email: Mapped[Optional["Email"]] = relationship(
        "Email", back_populates="history_entries"
    )
