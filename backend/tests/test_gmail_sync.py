import base64
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base, Email, User
from backend.app.api import emails as emails_router
from backend.app.services import gmail_service
from backend.app.utils.security import (
    InvalidOAuthStateError,
    create_oauth_state,
    decrypt_token,
    encrypt_token,
    verify_oauth_state,
)


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("utf-8").rstrip("=")


@pytest.fixture()
def test_db(monkeypatch):
    """Provide an in-memory SQLite session shared across FastAPI TestClient requests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_fks(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, future=True)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    fernet_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setattr(settings, "token_encryption_key", type(settings.token_encryption_key)(fernet_key))
    monkeypatch.setattr(settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_client_secret", type(settings.google_client_secret)("test-secret"))

    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        app.dependency_overrides.clear()
        engine.dispose()


def test_token_encryption_roundtrip(test_db: Session) -> None:
    encrypted = encrypt_token("my-refresh-token-123")
    assert encrypted != "my-refresh-token-123"
    assert decrypt_token(encrypted) == "my-refresh-token-123"


def test_oauth_state_verification_and_tampering() -> None:
    state = create_oauth_state(redirect_to_frontend=False)
    payload = verify_oauth_state(state)
    assert payload["redirect"] is False

    tampered = state[:-4] + "abcd"
    with pytest.raises(InvalidOAuthStateError):
        verify_oauth_state(tampered)


def test_parse_gmail_message_plain_and_html_fallback() -> None:
    plain_raw = {
        "id": "m1",
        "threadId": "t1",
        "internalDate": "1700000000000",
        "payload": {
            "headers": [
                {"name": "From", "value": "HR <hr@example.com>"},
                {"name": "Subject", "value": "Interview Invitation"},
                {"name": "Date", "value": "Wed, 25 Nov 2026 10:00:00 +0000"},
            ],
            "mimeType": "multipart/alternative",
            "parts": [
                {"mimeType": "text/plain", "body": {"data": _b64url("Hello, join at 3pm.")}},
                {"mimeType": "text/html", "body": {"data": _b64url("<p>Hello, join at 3pm.</p>")}},
            ],
        },
    }
    parsed = gmail_service.parse_gmail_message(plain_raw)
    assert parsed["gmail_message_id"] == "m1"
    assert parsed["thread_id"] == "t1"
    assert parsed["sender"] == "HR <hr@example.com>"
    assert parsed["subject"] == "Interview Invitation"
    assert parsed["body"] == "Hello, join at 3pm."

    html_only_raw = {
        "id": "m2",
        "threadId": "t2",
        "internalDate": "1700000000000",
        "payload": {
            "headers": [{"name": "From", "value": "billing@example.com"}],
            "mimeType": "text/html",
            "body": {"data": _b64url("<div>Invoice due <b>Friday</b></div>")},
        },
    }
    parsed_html = gmail_service.parse_gmail_message(html_only_raw)
    assert "Invoice due Friday" in parsed_html["body"]


def test_sync_prevents_duplicates_and_lists_emails(test_db: Session, monkeypatch) -> None:
    user = User(
        name="Dhruv",
        email="dhruv@example.com",
        encrypted_refresh_token=encrypt_token("refresh-xyz"),
    )
    test_db.add(user)
    test_db.commit()

    raw_messages = {
        "msg-1": {
            "id": "msg-1",
            "threadId": "thread-1",
            "payload": {
                "headers": [
                    {"name": "From", "value": "prof@uni.edu"},
                    {"name": "Subject", "value": "Assignment 2"},
                    {"name": "Date", "value": "Thu, 26 Nov 2026 09:00:00 +0000"},
                ],
                "mimeType": "text/plain",
                "body": {"data": _b64url("Submit assignment by Monday.")},
            },
        },
        "msg-2": {
            "id": "msg-2",
            "threadId": "thread-1",
            "payload": {
                "headers": [
                    {"name": "From", "value": "prof@uni.edu"},
                    {"name": "Subject", "value": "Re: Assignment 2"},
                    {"name": "Date", "value": "Thu, 26 Nov 2026 11:00:00 +0000"},
                ],
                "mimeType": "text/plain",
                "body": {"data": _b64url("Deadline extended to Wednesday.")},
            },
        },
    }

    mock_service = MagicMock()
    mock_messages = mock_service.users.return_value.messages.return_value
    mock_messages.list.return_value.execute.return_value = {
        "messages": [{"id": "msg-1"}, {"id": "msg-2"}]
    }
    mock_messages.get.side_effect = lambda userId, id, format: MagicMock(
        execute=MagicMock(return_value=raw_messages[id])
    )
    monkeypatch.setattr(gmail_service, "build_gmail_service", lambda u: mock_service)
    monkeypatch.setattr(emails_router, "process_unprocessed_emails", lambda ids: None)

    client = TestClient(app)

    # First sync: 2 new emails
    res1 = client.post("/api/emails/sync?max_results=10")
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["fetched"] == 2
    assert body1["new_emails"] == 2
    assert body1["skipped_duplicates"] == 0

    # Second sync: 0 new emails, 2 skipped duplicates
    res2 = client.post("/api/emails/sync?max_results=10")
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["fetched"] == 2
    assert body2["new_emails"] == 0
    assert body2["skipped_duplicates"] == 2

    # List & detail endpoints
    list_res = client.get("/api/emails")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] == 2
    first_id = list_data["items"][0]["email_id"]

    detail_res = client.get(f"/api/emails/{first_id}")
    assert detail_res.status_code == 200
    assert "Deadline extended" in detail_res.json()["body"]

    # Auth status & disconnect (never exposes tokens)
    status_res = client.get("/api/auth/status")
    assert status_res.status_code == 200
    assert status_res.json()["connected"] is True
    assert "encrypted_refresh_token" not in status_res.json()

    disc_res = client.post("/api/auth/disconnect")
    assert disc_res.status_code == 200
    assert disc_res.json()["disconnected"] is True

    status_after = client.get("/api/auth/status")
    assert status_after.json()["connected"] is False
