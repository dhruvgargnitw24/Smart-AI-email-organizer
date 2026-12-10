from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.email import Email
from backend.app.schemas.ml import ClassifyEmailResponse, MLStatusResponse
from backend.app.services.ml_service import classify_and_store_prediction, get_inference_service

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.get("/status", response_model=MLStatusResponse, summary="Check LSTM model artifact status")
def get_ml_status() -> MLStatusResponse:
    """Report load status for tokenizer.pkl and the three independent .keras LSTM models."""
    status_data = get_inference_service().get_status()
    return MLStatusResponse(**status_data)


@router.post("/reload", response_model=MLStatusResponse, summary="Reload LSTM model artifacts")
def reload_ml_models() -> MLStatusResponse:
    """Reload tokenizer.pkl and .keras models from disk without restarting the server."""
    service = get_inference_service()
    service.reload()
    return MLStatusResponse(**service.get_status())


@router.post(
    "/classify/{email_id}",
    response_model=ClassifyEmailResponse,
    summary="Run independent LSTM classifiers on a stored email",
)
def classify_email(email_id: int, db: Session = Depends(get_db)) -> ClassifyEmailResponse:
    """Classify an email across category, urgency, and reply_required LSTM models."""
    email_obj = db.execute(select(Email).where(Email.email_id == email_id)).scalar_one_or_none()
    if email_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")

    service = get_inference_service()
    prediction = classify_and_store_prediction(db=db, email=email_obj, service=service)
    loaded_count = sum(1 for runner in service.tasks.values() if runner.is_loaded)

    if prediction is None:
        return ClassifyEmailResponse(email_id=email_obj.email_id, models_loaded=loaded_count)

    return ClassifyEmailResponse(
        email_id=email_obj.email_id,
        category=prediction.category,
        category_confidence=prediction.category_confidence,
        urgency=prediction.urgency,
        urgency_confidence=prediction.urgency_confidence,
        reply_required=prediction.reply_required,
        reply_confidence=prediction.reply_confidence,
        models_loaded=loaded_count,
    )
