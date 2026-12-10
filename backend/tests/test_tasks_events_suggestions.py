from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base, Email, EmailPrediction, Event, Task, User


@pytest.fixture()
def db_session() -> Session:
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
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        app.dependency_overrides.clear()
        engine.dispose()


def _seed_pending_items(db: Session):
    now = datetime.now(timezone.utc)
    user = User(name="Dhruv", email="dhruv@example.com")
    db.add(user)
    db.flush()

    email = Email(
        user_id=user.user_id,
        gmail_message_id="msg-100",
        thread_id="thread-100",
        sender="recruiter@corp.com",
        subject="Interview & Documents",
        body="Please send your transcript and join the interview.",
        received_at=now,
        processed_at=now,
    )
    db.add(email)
    db.flush()

    db.add(
        EmailPrediction(
            email_id=email.email_id,
            category="Career & Jobs",
            category_confidence=0.92,
            urgency="High",
            urgency_confidence=0.89,
            reply_required="Yes",
            reply_confidence=0.95,
        )
    )

    task = Task(
        source_email_id=email.email_id,
        title="Send transcript",
        deadline=now + timedelta(days=2),
        priority="high",
        status="pending",
        review_status="pending",
    )
    ev_keep = Event(
        source_email_id=email.email_id,
        title="System Design Interview",
        start_time=now + timedelta(days=3),
        end_time=now + timedelta(days=3, hours=1),
        location="Online",
        meeting_link="https://meet.example.com/123",
        status="confirmed",
        review_status="pending",
    )
    ev_reject = Event(
        source_email_id=email.email_id,
        title="Optional Coffee Chat",
        start_time=now + timedelta(days=4),
        status="confirmed",
        review_status="pending",
    )
    db.add_all([task, ev_keep, ev_reject])
    db.commit()
    return task, ev_keep, ev_reject


def test_human_in_the_loop_approval_editing_rejection_and_crud(db_session: Session) -> None:
    task, ev_keep, ev_reject = _seed_pending_items(db_session)
    client = TestClient(app)

    # 1. Pending items must NOT appear in confirmed tasks/events
    assert client.get("/api/tasks").json() == []
    assert client.get("/api/events").json() == []

    # 2. Pending suggestions endpoint returns all 3 pending items with source_email
    sugg = client.get("/api/suggestions").json()
    assert sugg["total_pending"] == 3
    assert sugg["tasks"][0]["source_email"]["subject"] == "Interview & Documents"

    # 3. Edit and approve task
    approve_task_res = client.post(
        f"/api/suggestions/tasks/{task.task_id}/approve",
        json={"title": "Send official transcript PDF", "priority": "high"},
    )
    assert approve_task_res.status_code == 200
    assert approve_task_res.json()["review_status"] == "approved"
    assert approve_task_res.json()["title"] == "Send official transcript PDF"

    # Re-approving should fail with 400
    assert client.post(f"/api/suggestions/tasks/{task.task_id}/approve").status_code == 400

    # 4. Approve ev_keep and reject ev_reject
    assert client.post(f"/api/suggestions/events/{ev_keep.event_id}/approve").status_code == 200
    assert client.post(f"/api/suggestions/events/{ev_reject.event_id}/reject").status_code == 200

    # Suggestions now empty
    assert client.get("/api/suggestions").json()["total_pending"] == 0

    # Confirmed lists show only approved items
    tasks_list = client.get("/api/tasks?priority=high&status=pending").json()
    assert len(tasks_list) == 1
    events_list = client.get("/api/events?upcoming_only=true").json()
    assert len(events_list) == 1
    assert events_list[0]["event_id"] == ev_keep.event_id

    # 5. Dashboard summary reflects counts accurately
    dash = client.get("/api/dashboard/summary").json()
    assert dash["total_emails"] == 1
    assert dash["high_urgency_emails_count"] == 1
    assert dash["pending_suggestions_count"] == 0
    assert dash["pending_tasks_count"] == 1
    assert dash["upcoming_events_count"] == 1

    # 6. Complete task & inspect history
    comp = client.post(f"/api/tasks/{task.task_id}/complete")
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    detail = client.get(f"/api/tasks/{task.task_id}").json()
    change_types = [h["change_type"] for h in detail["history_entries"]]
    assert "edited_and_approved" in change_types
    assert "completed" in change_types

    # 7. Edit and delete event & task
    patch_ev = client.patch(
        f"/api/events/{ev_keep.event_id}",
        json={"location": "Google Meet"},
    )
    assert patch_ev.status_code == 200
    assert patch_ev.json()["location"] == "Google Meet"

    assert client.delete(f"/api/events/{ev_keep.event_id}").status_code == 204
    assert client.delete(f"/api/tasks/{task.task_id}").status_code == 204
    assert client.get("/api/tasks").json() == []
    assert client.get("/api/events").json() == []
