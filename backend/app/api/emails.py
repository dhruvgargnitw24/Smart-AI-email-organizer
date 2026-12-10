from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.app.database import get_db
from backend.app.models.email import Email
from backend.app.models.user import User
from backend.app.schemas.email import (
    EmailDetailOut,
    EmailListResponse,
    EmailSummaryOut,
    EmailSyncResponse,
)
from backend.app.schemas.llm import ProcessEmailResponse
from backend.app.services.email_processor import (
    process_single_email,
    process_unprocessed_emails,
)
from backend.app.services.gmail_service import (
    GmailAPIError,
    GmailAuthError,
    GmailConfigurationError,
    sync_user_emails,
)
from backend.app.llm import LLMAPIError, LLMConfigurationError
from backend.app.utils.security import TokenEncryptionError

router = APIRouter(prefix="/emails", tags=["Emails"])


def _resolve_connected_user(db: Session, user_id: Optional[int]) -> User:
    if user_id is not None:
        user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    else:
        user = (
            db.execute(
                select(User)
                .where(User.encrypted_refresh_token.is_not(None))
                .order_by(User.user_id.desc())
            )
            .scalars()
            .first()
        )
    if user is None or not user.encrypted_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No connected Gmail account found. Connect Gmail via /api/auth/google/login.",
        )
    return user


@router.post("/sync", response_model=EmailSyncResponse, summary="Manually synchronize Gmail")
def sync_emails(
    background_tasks: BackgroundTasks,
    user_id: Optional[int] = Query(default=None, ge=1, description="User ID to sync. Omit to use the most recent connected account."),
    max_results: int = Query(default=25, ge=1, le=100),
    query: Optional[str] = Query(default=None, max_length=500, description="Optional Gmail search query"),
    db: Session = Depends(get_db),
) -> EmailSyncResponse:
    """Fetch new emails from Gmail, store non-duplicates, and queue background processing."""
    user = _resolve_connected_user(db, user_id)
    cleaned_query = query.strip() if query else None
    try:
        result = sync_user_emails(
            db=db,
            user=user,
            max_results=max_results,
            query=cleaned_query or None,
        )
    except (GmailConfigurationError, TokenEncryptionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except GmailAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except GmailAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    if result.new_email_ids:
        background_tasks.add_task(process_unprocessed_emails, result.new_email_ids)

    return EmailSyncResponse(
        user_id=result.user_id,
        fetched=result.fetched,
        new_emails=len(result.new_email_ids),
        skipped_duplicates=result.skipped_duplicates,
        queued_for_processing=len(result.new_email_ids),
        synced_at=result.synced_at,
    )


@router.get("", response_model=EmailListResponse, summary="List synchronized emails")
def list_emails(
    user_id: Optional[int] = Query(default=None),
    thread_id: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> EmailListResponse:
    """Return paginated synchronized emails ordered by received timestamp descending."""
    filters = []
    if user_id is not None:
        filters.append(Email.user_id == user_id)
    if thread_id:
        filters.append(Email.thread_id == thread_id)

    total = db.execute(select(func.count(Email.email_id)).where(*filters)).scalar_one()
    emails = (
        db.execute(
            select(Email)
            .options(joinedload(Email.prediction))
            .where(*filters)
            .order_by(Email.received_at.desc(), Email.email_id.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    return EmailListResponse(
        items=[EmailSummaryOut.model_validate(e) for e in emails],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{email_id}", response_model=EmailDetailOut, summary="Get email details")
def get_email_detail(email_id: int, db: Session = Depends(get_db)) -> EmailDetailOut:
    """Retrieve a single email with its full body and ML predictions."""
    email_obj = (
        db.execute(
            select(Email)
            .options(joinedload(Email.prediction))
            .where(Email.email_id == email_id)
        )
        .scalars()
        .first()
    )
    if email_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")
    return EmailDetailOut.model_validate(email_obj)


@router.post(
    "/{email_id}/process",
    response_model=ProcessEmailResponse,
    summary="Run ML classification and thread-aware LLM extraction on an email",
)
def process_email_endpoint(
    email_id: int,
    force: bool = Query(default=False, description="Reprocess even if processed_at is already set."),
    db: Session = Depends(get_db),
) -> ProcessEmailResponse:
    """Process a single email through LSTM classification and LLM extraction."""
    email_obj = db.execute(select(Email).where(Email.email_id == email_id)).scalar_one_or_none()
    if email_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")

    try:
        outcome = process_single_email(db=db, email=email_obj, force=force)
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except LLMAPIError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return ProcessEmailResponse(
        email_id=outcome.email_id,
        already_processed=outcome.already_processed,
        ml_models_loaded=outcome.ml_models_loaded,
        llm_executed=outcome.llm_executed,
        tasks_affected=outcome.tasks_affected,
        events_affected=outcome.events_affected,
        processed_at=outcome.processed_at,
    )
