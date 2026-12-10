import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models.email import Email, EmailPrediction
from backend.ml.inference.predict import EmailPredictionResult, LSTMInferenceService

logger = logging.getLogger(__name__)

_inference_service: Optional[LSTMInferenceService] = None


def get_inference_service() -> LSTMInferenceService:
    """Return the singleton LSTMInferenceService configured from settings."""
    global _inference_service
    if _inference_service is None:
        _inference_service = LSTMInferenceService(artifacts_dir=settings.ml_models_dir)
    return _inference_service


def classify_and_store_prediction(
    db: Session,
    email: Email,
    service: Optional[LSTMInferenceService] = None,
) -> Optional[EmailPrediction]:
    """Run independent GloVe + LSTM inference and upsert EmailPrediction."""
    active_service = service or get_inference_service()
    result: EmailPredictionResult = active_service.predict(email.subject, email.body)
    if result.models_loaded == 0:
        logger.info(
            "Skipping DB prediction insert for email_id=%s (no trained LSTM artifacts loaded).",
            email.email_id,
        )
        return None

    prediction = db.execute(
        select(EmailPrediction).where(EmailPrediction.email_id == email.email_id)
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if prediction is None:
        prediction = EmailPrediction(
            email_id=email.email_id,
            category=result.category.label,
            category_confidence=result.category.confidence,
            urgency=result.urgency.label,
            urgency_confidence=result.urgency.confidence,
            reply_required=result.reply_required.label,
            reply_confidence=result.reply_required.confidence,
            predicted_at=now,
        )
        db.add(prediction)
    else:
        prediction.category = result.category.label
        prediction.category_confidence = result.category.confidence
        prediction.urgency = result.urgency.label
        prediction.urgency_confidence = result.urgency.confidence
        prediction.reply_required = result.reply_required.label
        prediction.reply_confidence = result.reply_required.confidence
        prediction.predicted_at = now

    db.commit()
    db.refresh(prediction)
    return prediction
