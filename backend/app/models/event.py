from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

if TYPE_CHECKING:
    from backend.app.models.email import Email
    from backend.app.models.history import TaskEventHistory


class Event(Base):
    """Meeting, interview, or scheduled event extracted from an email."""

    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_review_status_status", "review_status", "status"),
        Index("ix_events_start_time", "start_time"),
    )

    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_email_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("emails.email_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    meeting_link: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="confirmed")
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

    source_email: Mapped["Email"] = relationship("Email", back_populates="events")
    history_entries: Mapped[List["TaskEventHistory"]] = relationship(
        "TaskEventHistory",
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
