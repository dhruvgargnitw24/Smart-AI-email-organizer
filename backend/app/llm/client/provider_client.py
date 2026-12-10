import logging
import time
from typing import Any, Dict

import httpx

from backend.app.config import settings

logger = logging.getLogger(__name__)

RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}


class LLMConfigurationError(Exception):
    """Raised when LLM provider credentials are missing or invalid."""


class LLMAPIError(Exception):
    """Raised when the configured LLM provider fails or returns invalid output."""


def _post_with_retry(
    url: str,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    max_retries: int = 3,
) -> Dict[str, Any]:
    """Send an HTTP POST request to an LLM provider with bounded exponential backoff."""
    delay = 1.0
    for attempt in range(max_retries):
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=45.0)
        except httpx.RequestError as exc:
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise LLMAPIError(f"LLM network request failed: {exc.__class__.__name__}") from exc

        if response.status_code in RETRYABLE_HTTP_CODES and attempt < max_retries - 1:
            logger.warning("LLM API returned HTTP %s; retrying in %.1fs", response.status_code, delay)
            time.sleep(delay)
            delay *= 2
            continue

        if response.status_code >= 400:
            raise LLMAPIError(f"LLM API returned HTTP {response.status_code}.")
        return response.json()

    raise LLMAPIError("LLM API request failed after retries.")


def call_llm_provider(system_prompt: str, user_prompt: str) -> str:
    """Call the configured LLM provider (openai, openai_compatible, gemini, or anthropic)."""
    provider = settings.llm_provider.strip().lower()
    api_key = settings.llm_api_key.get_secret_value().strip()
    model = settings.llm_model.strip()
    base_url = settings.llm_base_url.strip().rstrip("/")

    if not api_key:
        raise LLMConfigurationError("LLM_API_KEY is not configured in .env.")

    if provider in {"openai", "openai_compatible"}:
        url = f"{base_url or 'https://api.openai.com/v1'}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": model or "gpt-4o-mini",
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        data = _post_with_retry(url, headers, payload)
        return data["choices"][0]["message"]["content"]

    if provider == "gemini":
        chosen_model = model or "gemini-2.0-flash"
        endpoint_base = base_url or "https://generativelanguage.googleapis.com/v1beta"
        url = f"{endpoint_base}/models/{chosen_model}:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }
        data = _post_with_retry(url, headers, payload)
        return data["candidates"][0]["content"]["parts"][0]["text"]

    if provider == "anthropic":
        url = f"{base_url or 'https://api.anthropic.com/v1'}/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model or "claude-3-5-sonnet-latest",
            "max_tokens": 2048,
            "temperature": 0.0,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        data = _post_with_retry(url, headers, payload)
        return data["content"][0]["text"]

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. "
        "Use one of: openai, openai_compatible, gemini, anthropic."
    )
