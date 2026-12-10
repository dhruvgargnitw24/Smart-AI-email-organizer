import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base, Email, Event, Task, TaskEventHistory, User
from backend.app.schemas.llm import LLMExtractionResult
from backend.app.llm.extraction import extractor as llm_extractor
from backend.app.services import email_processor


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


def test_pydantic_handles_ambiguous_dates_and_multiple_tasks() -> None:
    payload = {
        "tasks": [
            {
                "action": "create",
                "title": "Confirm attendance",
                "deadline": "TBD",
                "priority": "HIGH",
            },
            {
                "action": "create",
                "title": "Send portfolio PDF",
                "deadline": "2026-12-10T17:00:00Z",
                "priority": "medium",
            },
        ],
        "events": [],
    }
    validated = LLMExtractionResult.model_validate(payload)
    assert len(validated.tasks) == 2
    assert validated.tasks[0].deadline is None
    assert validated.tasks[0].priority == "high"
    assert validated.tasks[1].deadline is not None


def test_thread_aware_updates_postponement_and_thread_isolation(
    db_session: Session, monkeypatch
) -> None:
    user = User(name="Dhruv", email="dhruv@example.com")
    db_session.add(user)
    db_session.flush()

    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    email_1 = Email(
        user_id=user.user_id,
        gmail_message_id="msg-t1-1",
        thread_id="thread-A",
        sender="hr@company.com",
        subject="Technical Interview",
        body="Interview on Dec 5 at 10am UTC. Please send your resume beforehand.",
        received_at=t0,
    )
    email_2 = Email(
        user_id=user.user_id,
        gmail_message_id="msg-t1-2",
        thread_id="thread-A",
        sender="hr@company.com",
        subject="Re: Technical Interview",
        body="Sorry, the interview is postponed until further notice. Resume deadline is Dec 8.",
        received_at=t0 + timedelta(hours=2),
    )
    email_other_thread = Email(
        user_id=user.user_id,
        gmail_message_id="msg-t2-1",
        thread_id="thread-B",
        sender="other@company.com",
        subject="Unrelated Thread",
        body="Cancel task.",
        received_at=t0 + timedelta(hours=3),
    )
    db_session.add_all([email_1, email_2, email_other_thread])
    db_session.commit()

    # Stub ML service with 0 models loaded so test focuses on LLM + thread logic
    class _NoML:
        tasks = {}

        def predict(self, subject: str, body: str):
            from backend.ml.inference.predict import EmailPredictionResult, TaskPrediction

            return EmailPredictionResult(
                category=TaskPrediction(),
                urgency=TaskPrediction(),
                reply_required=TaskPrediction(),
                models_loaded=0,
            )

    monkeypatch.setattr(email_processor, "get_inference_service", lambda: _NoML())

    # 1. Process email_1 -> creates 1 pending task & 1 pending event
    monkeypatch.setattr(
        llm_extractor,
        "call_llm_provider",
        lambda sys_p, usr_p: json.dumps(
            {
                "tasks": [
                    {
                        "action": "create",
                        "title": "Send resume",
                        "deadline": "2026-12-04T18:00:00Z",
                        "priority": "high",
                    }
                ],
                "events": [
                    {
                        "action": "create",
                        "title": "Technical Interview",
                        "start_time": "2026-12-05T10:00:00Z",
                        "end_time": "2026-12-05T11:00:00Z",
                        "meeting_link": "https://meet.example.com/abc",
                    }
                ],
            }
        ),
    )
    out1 = email_processor.process_single_email(db_session, email_1)
    assert out1.tasks_affected == 1
    assert out1.events_affected == 1

    created_task = db_session.execute(select(Task)).scalar_one()
    created_event = db_session.execute(select(Event)).scalar_one()
    assert created_task.review_status == "pending"
    assert created_event.review_status == "pending"

    # Duplicate processing check
    dup_out = email_processor.process_single_email(db_session, email_1)
    assert dup_out.already_processed is True

    # 2. Process email_2 in SAME thread -> updates task deadline & postpones event without new date
    monkeypatch.setattr(
        llm_extractor,
        "call_llm_provider",
        lambda sys_p, usr_p: json.dumps(
            {
                "tasks": [
                    {
                        "action": "update",
                        "target_task_id": created_task.task_id,
                        "title": "Send resume",
                        "deadline": "2026-12-08T18:00:00Z",
                        "priority": "medium",
                    }
                ],
                "events": [
                    {
                        "action": "postpone",
                        "target_event_id": created_event.event_id,
                        "title": "Technical Interview",
                        "start_time": None,
                        "end_time": None,
                        "postponed_without_new_date": True,
                    }
                ],
            }
        ),
    )
    out2 = email_processor.process_single_email(db_session, email_2)
    assert out2.tasks_affected == 1
    assert out2.events_affected == 1

    db_session.refresh(created_task)
    db_session.refresh(created_event)
    assert db_session.execute(select(Task)).scalars().all() == [created_task]
    assert db_session.execute(select(Event)).scalars().all() == [created_event]
    assert created_task.deadline.day == 8
    assert created_event.status == "postponed"
    assert created_event.start_time is None
    assert created_event.end_time is None

    # 3. Process email_other_thread in DIFFERENT thread attempting to cancel thread-A's task
    monkeypatch.setattr(
        llm_extractor,
        "call_llm_provider",
        lambda sys_p, usr_p: json.dumps(
            {
                "tasks": [
                    {
                        "action": "cancel",
                        "target_task_id": created_task.task_id,
                        "title": "Send resume",
                    }
                ],
                "events": [],
            }
        ),
    )
    client = TestClient(app)
    res = client.post(f"/api/emails/{email_other_thread.email_id}/process")
    assert res.status_code == 200
    assert res.json()["tasks_affected"] == 0

    db_session.refresh(created_task)
    assert created_task.status == "pending"

    history_rows = db_session.execute(select(TaskEventHistory)).scalars().all()
    assert len(history_rows) == 4  # 2 created + 1 task updated + 1 event postponed
