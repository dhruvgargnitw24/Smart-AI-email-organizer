from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.models import (
    Base,
    Email,
    EmailPrediction,
    Event,
    Task,
    TaskEventHistory,
    User,
)


@pytest.fixture()
def db_session() -> Session:
    """Create an isolated in-memory SQLite database with FK enforcement for model tests."""
    engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, future=True)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_user_email_prediction_task_event_history_relationships(db_session: Session) -> None:
    user = User(name="Alex", email="alex@example.com", encrypted_refresh_token="enc-token")
    db_session.add(user)
    db_session.flush()

    email = Email(
        user_id=user.user_id,
        gmail_message_id="msg-001",
        thread_id="thread-001",
        sender="boss@example.com",
        subject="Project Review",
        body="Please send the report by Friday.",
        received_at=datetime.now(timezone.utc),
    )
    db_session.add(email)
    db_session.flush()

    prediction = EmailPrediction(
        email_id=email.email_id,
        category="Career & Jobs",
        category_confidence=0.88,
        urgency="High",
        urgency_confidence=0.91,
        reply_required="Yes",
        reply_confidence=0.95,
    )
    task = Task(
        source_email_id=email.email_id,
        title="Send project report",
        priority="high",
        status="pending",
        review_status="pending",
    )
    ev = Event(
        source_email_id=email.email_id,
        title="Project Review Meeting",
        location="Zoom",
        status="confirmed",
        review_status="pending",
    )
    db_session.add_all([prediction, task, ev])
    db_session.flush()

    history = TaskEventHistory(
        entity_type="task",
        task_id=task.task_id,
        source_email_id=email.email_id,
        change_type="created",
        old_value=None,
        new_value={"title": "Send project report", "review_status": "pending"},
    )
    db_session.add(history)
    db_session.commit()

    assert email.prediction.category == "Career & Jobs"
    assert len(email.tasks) == 1
    assert len(email.events) == 1
    assert len(task.history_entries) == 1


def test_duplicate_gmail_message_id_per_user_rejected(db_session: Session) -> None:
    user = User(name="Alex", email="alex@example.com")
    db_session.add(user)
    db_session.flush()

    now = datetime.now(timezone.utc)
    db_session.add(
        Email(
            user_id=user.user_id,
            gmail_message_id="dup-msg",
            thread_id="t1",
            sender="a@b.com",
            subject="Hello",
            body="World",
            received_at=now,
        )
    )
    db_session.commit()

    db_session.add(
        Email(
            user_id=user.user_id,
            gmail_message_id="dup-msg",
            thread_id="t1",
            sender="a@b.com",
            subject="Hello",
            body="World",
            received_at=now,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_history_check_constraint_rejects_both_null(db_session: Session) -> None:
    history = TaskEventHistory(
        entity_type="task",
        task_id=None,
        event_id=None,
        change_type="created",
    )
    db_session.add(history)
    with pytest.raises(IntegrityError):
        db_session.commit()
