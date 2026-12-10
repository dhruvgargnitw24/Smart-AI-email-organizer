from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.email import EmailSummaryOut


class HistoryEntryOut(BaseModel):
    """Audit log entry from task_event_history."""

    model_config = ConfigDict(from_attributes=True)

    history_id: int
    entity_type: str
    task_id: Optional[int] = None
    event_id: Optional[int] = None
    source_email_id: Optional[int] = None
    change_type: str
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    changed_at: datetime


class SourceEmailBrief(BaseModel):
    """Minimal source email context shown on tasks, events, and suggestions."""

    model_config = ConfigDict(from_attributes=True)

    email_id: int
    subject: str
    sender: str
    thread_id: str
    received_at: datetime


class TaskOut(BaseModel):
    """Task representation for listings and suggestion review."""

    model_config = ConfigDict(from_attributes=True)

    task_id: int
    source_email_id: int
    title: str
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    priority: str
    status: str
    review_status: str
    created_at: datetime
    updated_at: datetime
    source_email: Optional[SourceEmailBrief] = None


class TaskDetailOut(TaskOut):
    """Task detail including full change history."""

    history_entries: List[HistoryEntryOut] = Field(default_factory=list)


class TaskUpdateRequest(BaseModel):
    """Editable fields when updating a task or editing a suggestion before approval."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    priority: Optional[Literal["high", "medium", "low"]] = None
    status: Optional[Literal["pending", "in_progress", "completed", "cancelled"]] = None


class EventOut(BaseModel):
    """Event representation for listings and suggestion review."""

    model_config = ConfigDict(from_attributes=True)

    event_id: int
    source_email_id: int
    title: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: Optional[str] = None
    meeting_link: Optional[str] = None
    status: str
    review_status: str
    created_at: datetime
    updated_at: datetime
    source_email: Optional[SourceEmailBrief] = None


class EventDetailOut(EventOut):
    """Event detail including full change history."""

    history_entries: List[HistoryEntryOut] = Field(default_factory=list)


class EventUpdateRequest(BaseModel):
    """Editable fields when updating an event or editing a suggestion before approval."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: Optional[str] = Field(default=None, max_length=500)
    meeting_link: Optional[str] = None
    status: Optional[
        Literal["confirmed", "postponed", "rescheduled", "cancelled", "tentative"]
    ] = None


class PendingSuggestionsResponse(BaseModel):
    """All AI-extracted tasks and events awaiting human review."""

    tasks: List[TaskOut]
    events: List[EventOut]
    total_pending: int


class DashboardSummaryResponse(BaseModel):
    """Aggregated overview metrics and top items for the main dashboard."""

    total_emails: int
    unprocessed_emails: int
    high_urgency_emails_count: int
    pending_suggestions_count: int
    pending_tasks_count: int
    completed_tasks_count: int
    upcoming_events_count: int
    pending_tasks: List[TaskOut]
    upcoming_events: List[EventOut]
    high_priority_emails: List[EmailSummaryOut]
