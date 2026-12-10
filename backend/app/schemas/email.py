from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EmailPredictionOut(BaseModel):
    """ML classification output attached to an email."""

    model_config = ConfigDict(from_attributes=True)

    category: Optional[str] = None
    category_confidence: Optional[float] = None
    urgency: Optional[str] = None
    urgency_confidence: Optional[float] = None
    reply_required: Optional[str] = None
    reply_confidence: Optional[float] = None
    predicted_at: datetime


class EmailSummaryOut(BaseModel):
    """Summary representation of an email for inbox listings."""

    model_config = ConfigDict(from_attributes=True)

    email_id: int
    user_id: int
    gmail_message_id: str
    thread_id: str
    sender: str
    subject: str
    received_at: datetime
    processed_at: Optional[datetime] = None
    prediction: Optional[EmailPredictionOut] = None


class EmailDetailOut(EmailSummaryOut):
    """Full email representation including message body."""

    body: str
    created_at: datetime


class EmailListResponse(BaseModel):
    """Paginated list of synchronized emails."""

    items: List[EmailSummaryOut]
    total: int
    limit: int
    offset: int


class EmailSyncRequest(BaseModel):
    """Parameters for manual Gmail synchronization."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "max_results": 25,
                "query": None,
                "user_id": None,
            }
        }
    )

    max_results: int = Field(default=25, ge=1, le=100)
    query: Optional[str] = Field(default=None, max_length=500)
    user_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Optional user ID. Omit or pass null to sync the connected Gmail account.",
    )


class EmailSyncResponse(BaseModel):
    """Result summary of a manual Gmail synchronization run."""

    user_id: int
    fetched: int
    new_emails: int
    skipped_duplicates: int
    queued_for_processing: int
    synced_at: datetime
