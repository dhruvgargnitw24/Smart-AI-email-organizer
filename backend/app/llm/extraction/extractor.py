import json
import logging
import re
from typing import List

from pydantic import ValidationError

from backend.app.llm.client.provider_client import LLMAPIError, call_llm_provider
from backend.app.llm.prompts.extraction_prompt import (
    COMMON_SYSTEM_PROMPT,
    format_thread_context,
)
from backend.app.models.email import Email
from backend.app.models.event import Event
from backend.app.models.task import Task
from backend.app.schemas.llm import LLMExtractionResult

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    return cleaned


def extract_email_actions(
    email: Email,
    thread_messages: List[Email],
    thread_tasks: List[Task],
    thread_events: List[Event],
) -> LLMExtractionResult:
    """Run the common LLM extraction pipeline and validate output with Pydantic."""
    user_prompt = format_thread_context(email, thread_messages, thread_tasks, thread_events)
    raw_content = call_llm_provider(COMMON_SYSTEM_PROMPT, user_prompt)
    cleaned_json = _strip_json_fences(raw_content)

    try:
        parsed = json.loads(cleaned_json)
        return LLMExtractionResult.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning(
            "LLM output validation failed for email_id=%s: %s",
            email.email_id,
            exc.__class__.__name__,
        )
        raise LLMAPIError("LLM returned invalid JSON structure.") from exc
