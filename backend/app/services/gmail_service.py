import base64
import email.utils
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

import httpx
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models.email import Email
from backend.app.models.user import User
from backend.app.utils.security import decrypt_token, encrypt_token

logger = logging.getLogger(__name__)

T = TypeVar("T")

GMAIL_SCOPES: List[str] = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_USERINFO_URI = "https://www.googleapis.com/oauth2/v2/userinfo"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class GmailConfigurationError(Exception):
    """Raised when Google OAuth client credentials are missing or invalid."""


class GmailAuthError(Exception):
    """Raised when OAuth authorization or token refresh fails."""


class GmailAPIError(Exception):
    """Raised when Gmail API requests fail after retries."""


@dataclass
class SyncResult:
    """Summary returned by a manual Gmail synchronization run."""

    user_id: int
    fetched: int
    new_email_ids: List[int]
    skipped_duplicates: int
    synced_at: datetime


class _HTMLTextExtractor(HTMLParser):
    """Lightweight HTML-to-text converter for email bodies without text/plain."""

    def __init__(self) -> None:
        super().__init__()
        self._parts: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        lower = tag.lower()
        if lower in {"script", "style"}:
            self._skip_depth += 1
        elif lower in {"br", "p", "div", "li", "tr"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        return re.sub(r"\n{3,}", "\n\n", raw).strip()


def _strip_html(html_content: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(html_content)
    parser.close()
    return parser.get_text()


def _decode_base64url(data: Optional[str]) -> str:
    if not data:
        return ""
    padding = "=" * (-len(data) % 4)
    raw_bytes = base64.urlsafe_b64decode(data + padding)
    return raw_bytes.decode("utf-8", errors="replace")


def _extract_body_from_payload(payload: Dict[str, Any]) -> str:
    """Recursively extract email body, preferring text/plain over stripped text/html."""
    plain_parts: List[str] = []
    html_parts: List[str] = []

    def _walk(part: Dict[str, Any]) -> None:
        mime_type = (part.get("mimeType") or "").lower()
        body_data = (part.get("body") or {}).get("data")
        if mime_type == "text/plain" and body_data:
            plain_parts.append(_decode_base64url(body_data))
        elif mime_type == "text/html" and body_data:
            html_parts.append(_decode_base64url(body_data))

        for sub in part.get("parts") or []:
            _walk(sub)

    _walk(payload)

    if plain_parts:
        return "\n".join(p.strip() for p in plain_parts if p.strip()).strip()
    if html_parts:
        return _strip_html("\n".join(html_parts))
    return ""


def _parse_received_at(headers: Dict[str, str], internal_date_ms: Optional[str]) -> datetime:
    """Parse UTC timestamp from Date header, falling back to Gmail internalDate."""
    date_header = headers.get("date", "")
    if date_header:
        try:
            parsed = email.utils.parsedate_to_datetime(date_header)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (TypeError, ValueError):
            pass

    if internal_date_ms:
        try:
            return datetime.fromtimestamp(int(internal_date_ms) / 1000.0, tz=timezone.utc)
        except (TypeError, ValueError):
            pass

    return datetime.now(timezone.utc)


def parse_gmail_message(raw_msg: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a Gmail API message resource into Email model fields."""
    payload = raw_msg.get("payload") or {}
    headers_list = payload.get("headers") or []
    headers: Dict[str, str] = {}
    for h in headers_list:
        name = (h.get("name") or "").lower()
        if name and name not in headers:
            headers[name] = h.get("value") or ""

    return {
        "gmail_message_id": raw_msg["id"],
        "thread_id": raw_msg.get("threadId") or raw_msg["id"],
        "sender": headers.get("from", "Unknown Sender")[:512],
        "subject": headers.get("subject", "(No Subject)")[:1000],
        "body": _extract_body_from_payload(payload),
        "received_at": _parse_received_at(headers, raw_msg.get("internalDate")),
    }


def _require_oauth_config() -> Tuple[str, str, str]:
    client_id = settings.google_client_id.strip()
    client_secret = settings.google_client_secret.get_secret_value().strip()
    redirect_uri = settings.google_redirect_uri.strip()
    if not client_id or not client_secret:
        raise GmailConfigurationError(
            "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be configured in .env."
        )
    return client_id, client_secret, redirect_uri


def build_oauth_flow(state: Optional[str] = None) -> Flow:
    """Create a Google OAuth 2.0 Web Flow from application settings."""
    client_id, client_secret, redirect_uri = _require_oauth_config()
    client_config = {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": GOOGLE_AUTH_URI,
            "token_uri": GOOGLE_TOKEN_URI,
            "redirect_uris": [redirect_uri],
        }
    }
    return Flow.from_client_config(
        client_config=client_config,
        scopes=GMAIL_SCOPES,
        state=state,
        redirect_uri=redirect_uri,
    )


def get_authorization_url(state: str) -> str:
    """Generate the Google OAuth 2.0 consent screen URL."""
    flow = build_oauth_flow(state=state)
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return auth_url


def _fetch_google_userinfo(access_token: str) -> Dict[str, Any]:
    """Retrieve authenticated user's name and email from Google UserInfo endpoint."""
    response = httpx.get(
        GOOGLE_USERINFO_URI,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15.0,
    )
    if response.status_code != 200:
        raise GmailAuthError("Failed to retrieve Google user profile information.")
    return response.json()


def exchange_code_and_upsert_user(db: Session, code: str) -> User:
    """Exchange OAuth authorization code for tokens and persist encrypted refresh token."""
    flow = build_oauth_flow()
    try:
        flow.fetch_token(code=code)
    except Exception as exc:
        logger.warning("Google OAuth token exchange failed: %s", exc.__class__.__name__)
        raise GmailAuthError("Failed to exchange Google OAuth authorization code.") from exc

    creds = flow.credentials
    if not creds.token:
        raise GmailAuthError("Google OAuth did not return an access token.")

    userinfo = _fetch_google_userinfo(creds.token)
    email_addr = (userinfo.get("email") or "").strip().lower()
    if not email_addr:
        raise GmailAuthError("Google profile did not include an email address.")
    name = (userinfo.get("name") or email_addr.split("@")[0])[:255]

    user = db.execute(select(User).where(User.email == email_addr)).scalar_one_or_none()
    encrypted_refresh = encrypt_token(creds.refresh_token) if creds.refresh_token else None

    if user is None:
        if not encrypted_refresh:
            raise GmailAuthError(
                "Google did not return a refresh token. Please revoke app access and reconnect."
            )
        user = User(
            name=name,
            email=email_addr,
            encrypted_refresh_token=encrypted_refresh,
        )
        db.add(user)
    else:
        user.name = name
        if encrypted_refresh:
            user.encrypted_refresh_token = encrypted_refresh
        elif not user.encrypted_refresh_token:
            raise GmailAuthError(
                "No refresh token available. Please reconnect with consent."
            )

    db.commit()
    db.refresh(user)
    return user


def _execute_with_retry(request_fn: Callable[[], T], max_retries: int = 3) -> T:
    """Execute a Gmail API call with bounded exponential backoff on transient errors."""
    delay = 1.0
    for attempt in range(max_retries):
        try:
            return request_fn()
        except HttpError as exc:
            status_code = getattr(exc.resp, "status", None)
            if status_code in RETRYABLE_STATUS_CODES and attempt < max_retries - 1:
                logger.warning(
                    "Transient Gmail API error (HTTP %s). Retrying in %.1fs...",
                    status_code,
                    delay,
                )
                time.sleep(delay)
                delay *= 2
                continue
            raise GmailAPIError(f"Gmail API request failed (HTTP {status_code}).") from exc
    raise GmailAPIError("Gmail API request failed after retries.")


def build_gmail_service(user: User) -> Any:
    """Build an authenticated Gmail API client from a user's encrypted refresh token."""
    if not user.encrypted_refresh_token:
        raise GmailAuthError("User does not have a connected Gmail refresh token.")

    client_id, client_secret, _ = _require_oauth_config()
    refresh_token = decrypt_token(user.encrypted_refresh_token)

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=GOOGLE_TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=GMAIL_SCOPES,
    )
    try:
        creds.refresh(GoogleAuthRequest())
    except RefreshError as exc:
        raise GmailAuthError(
            "Gmail OAuth refresh token is invalid or revoked. Please reconnect Gmail."
        ) from exc

    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def sync_user_emails(
    db: Session,
    user: User,
    max_results: int = 25,
    query: Optional[str] = None,
) -> SyncResult:
    """Fetch emails from Gmail API and insert only non-duplicate messages."""
    service = build_gmail_service(user)

    list_kwargs: Dict[str, Any] = {"userId": "me", "maxResults": max_results}
    if query:
        list_kwargs["q"] = query

    list_resp = _execute_with_retry(lambda: service.users().messages().list(**list_kwargs).execute())
    message_refs = list_resp.get("messages") or []
    fetched_count = len(message_refs)

    if not message_refs:
        synced_at = datetime.now(timezone.utc)
        user.last_synced_at = synced_at
        db.commit()
        return SyncResult(
            user_id=user.user_id,
            fetched=0,
            new_email_ids=[],
            skipped_duplicates=0,
            synced_at=synced_at,
        )

    candidate_ids = [ref["id"] for ref in message_refs if ref.get("id")]
    existing_ids = set(
        db.execute(
            select(Email.gmail_message_id).where(
                Email.user_id == user.user_id,
                Email.gmail_message_id.in_(candidate_ids),
            )
        )
        .scalars()
        .all()
    )

    new_ids_to_fetch = [mid for mid in candidate_ids if mid not in existing_ids]
    skipped_duplicates = len(candidate_ids) - len(new_ids_to_fetch)

    new_emails: List[Email] = []
    for mid in new_ids_to_fetch:
        raw_msg = _execute_with_retry(
            lambda msg_id=mid: service.users()
            .messages()
            .get(userId="me", id=msg_id, format="full")
            .execute()
        )
        parsed = parse_gmail_message(raw_msg)
        new_emails.append(
            Email(
                user_id=user.user_id,
                gmail_message_id=parsed["gmail_message_id"],
                thread_id=parsed["thread_id"],
                sender=parsed["sender"],
                subject=parsed["subject"],
                body=parsed["body"],
                received_at=parsed["received_at"],
            )
        )

    synced_at = datetime.now(timezone.utc)
    try:
        db.add_all(new_emails)
        user.last_synced_at = synced_at
        db.commit()
    except IntegrityError:
        db.rollback()
        # Fallback if a concurrent sync inserted one of the same messages
        inserted_ids: List[int] = []
        for email_obj in new_emails:
            exists = db.execute(
                select(Email.email_id).where(
                    Email.user_id == user.user_id,
                    Email.gmail_message_id == email_obj.gmail_message_id,
                )
            ).scalar_one_or_none()
            if exists is None:
                db.add(email_obj)
                db.flush()
                inserted_ids.append(email_obj.email_id)
            else:
                skipped_duplicates += 1
        user.last_synced_at = synced_at
        db.commit()
        return SyncResult(
            user_id=user.user_id,
            fetched=fetched_count,
            new_email_ids=inserted_ids,
            skipped_duplicates=skipped_duplicates,
            synced_at=synced_at,
        )

    new_email_ids = [e.email_id for e in new_emails]
    return SyncResult(
        user_id=user.user_id,
        fetched=fetched_count,
        new_email_ids=new_email_ids,
        skipped_duplicates=skipped_duplicates,
        synced_at=synced_at,
    )
