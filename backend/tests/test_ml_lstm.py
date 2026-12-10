from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import Base, Email, User
from backend.app.services import ml_service as ml_svc
from backend.ml.inference.predict import (
    EmailPredictionResult,
    LSTMInferenceService,
    TaskPrediction,
)
from backend.ml.preprocessing.clean_text import clean_email_text, combine_subject_and_body
from backend.ml.preprocessing.embedding_matrix import build_embedding_matrix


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


def test_clean_text_and_embedding_matrix(tmp_path: Path) -> None:
    cleaned = clean_email_text("<p>Hi! Visit https://example.com or email hr@test.com.</p>")
    assert "url" in cleaned
    assert "email" in cleaned
    assert "<p>" not in cleaned

    combined = combine_subject_and_body("Urgent Meeting", "Join at 3pm.")
    assert combined == "urgent meeting join at 3pm."

    word_index = {"<OOV>": 1, "urgent": 2, "meeting": 3}
    glove_index = {"urgent": np.ones(100, dtype="float32")}
    matrix_path = tmp_path / "embedding_matrix.npy"
    matrix = build_embedding_matrix(
        word_index=word_index,
        glove_index=glove_index,
        max_vocab_size=100,
        embedding_dim=100,
        save_path=matrix_path,
    )
    assert matrix.shape == (4, 100)
    assert np.allclose(matrix[2], 1.0)
    assert np.allclose(matrix[3], 0.0)
    assert matrix_path.exists()


def test_missing_lstm_artifacts_do_not_fabricate_predictions(
    tmp_path: Path, db_session: Session, monkeypatch
) -> None:
    service = LSTMInferenceService(artifacts_dir=str(tmp_path))
    result = service.predict("Assignment 1", "Due Friday")
    assert result.models_loaded == 0
    assert result.category.label is None
    assert result.urgency.label is None
    assert result.reply_required.label is None

    monkeypatch.setattr(ml_svc, "_inference_service", service)
    client = TestClient(app)
    status_res = client.get("/api/ml/status")
    assert status_res.status_code == 200
    assert status_res.json()["tokenizer_loaded"] is False
    assert all(m["loaded"] is False for m in status_res.json()["models"])


def test_classify_email_endpoint_persists_predictions(
    db_session: Session, monkeypatch
) -> None:
    user = User(name="Alex", email="alex@example.com")
    db_session.add(user)
    db_session.flush()
    email = Email(
        user_id=user.user_id,
        gmail_message_id="m-lstm-1",
        thread_id="t-lstm-1",
        sender="hr@example.com",
        subject="Interview Tomorrow",
        body="Please confirm your attendance.",
        received_at=datetime.now(timezone.utc),
    )
    db_session.add(email)
    db_session.commit()

    class _StubService:
        tasks = {
            "category": type("T", (), {"is_loaded": True})(),
            "urgency": type("T", (), {"is_loaded": True})(),
            "reply": type("T", (), {"is_loaded": True})(),
        }

        def predict(self, subject: str, body: str) -> EmailPredictionResult:
            return EmailPredictionResult(
                category=TaskPrediction(label="Career & Jobs", confidence=0.91),
                urgency=TaskPrediction(label="High", confidence=0.87),
                reply_required=TaskPrediction(label="Yes", confidence=0.94),
                models_loaded=3,
            )

    monkeypatch.setattr(ml_svc, "_inference_service", _StubService())
    client = TestClient(app)
    res = client.post(f"/api/ml/classify/{email.email_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "Career & Jobs"
    assert data["urgency"] == "High"
    assert data["reply_required"] == "Yes"
    assert data["models_loaded"] == 3
