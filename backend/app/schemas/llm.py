from datetime import datetime, timezone
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


def _parse_optional_iso_datetime(value: Any) -> Optional[datetime]:
    """Safely parse ISO-8601 datetimes; return None for missing or ambiguous strings."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text or text.lower() in {"null", "none", "tbd", "unknown", "n/a"}:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


class ExtractedTaskItem(BaseModel):
    """Validated task action extracted by the LLM."""

    action: Literal["create", "update", "cancel", "confirm"] = "create"
    target_task_id: Optional[int] = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=500)
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    priority: Literal["high", "medium", "low"] = "medium"

    @field_validator("deadline", mode="before")
    @classmethod
    def _validate_deadline(cls, v: Any) -> Optional[datetime]:
        return _parse_optional_iso_datetime(v)

    @field_validator("priority", mode="before")
    @classmethod
    def _normalize_priority(cls, v: Any) -> str:
        if isinstance(v, str) and v.strip().lower() in {"high", "medium", "low"}:
            return v.strip().lower()
        return "medium"


class ExtractedEventItem(BaseModel):
    """Validated event/meeting action extracted by the LLM."""

    action: Literal["create", "update", "cancel", "postpone", "confirm"] = "create"
    target_event_id: Optional[int] = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=500)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: Optional[str] = Field(default=None, max_length=500)
    meeting_link: Optional[str] = None
    postponed_without_new_date: bool = False

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def _validate_event_times(cls, v: Any) -> Optional[datetime]:
        return _parse_optional_iso_datetime(v)


class LLMExtractionResult(BaseModel):
    """Top-level structured JSON payload returned by the common LLM extraction pipeline."""

    tasks: List[ExtractedTaskItem] = Field(default_factory=list)
    events: List[ExtractedEventItem] = Field(default_factory=list)


class ProcessEmailResponse(BaseModel):
    """Summary returned after running ML + LLM processing on an email."""

    email_id: int
    already_processed: bool
    ml_models_loaded: int
    llm_executed: bool
    tasks_affected: int
    events_affected: int
    processed_at: Optional[datetime] = None
