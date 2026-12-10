from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base

if TYPE_CHECKING:
    from backend.app.models.event import Event
    from backend.app.models.history import TaskEventHistory
    from backend.app.models.task import Task
    from backend.app.models.user import User


class Email(Base):
    """Synchronized Gmail message stored for classification and extraction."""

    __tablename__ = "emails"
    __table_args__ = (
        UniqueConstraint("user_id", "gmail_message_id", name="uq_emails_user_gmail_msg"),
        Index("ix_emails_user_thread", "user_id", "thread_id"),
        Index("ix_emails_received_at", "received_at"),
    )

    email_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gmail_message_id: Mapped[str] = mapped_column(String(255), nullable=False)
    thread_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sender: Mapped[str] = mapped_column(String(512), nullable=False)
    subject: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="emails")
    prediction: Mapped[Optional["EmailPrediction"]] = relationship(
        "EmailPrediction",
        back_populates="email",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    tasks: Mapped[List["Task"]] = relationship(
        "Task",
        back_populates="source_email",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    events: Mapped[List["Event"]] = relationship(
        "Event",
        back_populates="source_email",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    history_entries: Mapped[List["TaskEventHistory"]] = relationship(
        "TaskEventHistory",
        back_populates="source_email",
    )


class EmailPrediction(Base):
    """Independent ML classification results and confidence scores for an email."""

    __tablename__ = "email_predictions"

    prediction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("emails.email_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    category_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    urgency: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    urgency_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reply_required: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    reply_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    email: Mapped["Email"] = relationship("Email", back_populates="prediction")
