from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.auth import AuthStatusResponse, DisconnectResponse, OAuthLoginResponse
from backend.app.services.gmail_service import (
    GmailAuthError,
    GmailConfigurationError,
    exchange_code_and_upsert_user,
    get_authorization_url,
)
from backend.app.utils.security import (
    InvalidOAuthStateError,
    TokenEncryptionError,
    create_oauth_state,
    verify_oauth_state,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _get_target_user(db: Session, user_id: Optional[int]) -> Optional[User]:
    if user_id is not None:
        return db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    return (
        db.execute(
            select(User)
            .where(User.encrypted_refresh_token.is_not(None))
            .order_by(User.user_id.desc())
        )
        .scalars()
        .first()
    )


@router.get(
    "/google/login",
    response_model=OAuthLoginResponse,
    summary="Initiate Google OAuth 2.0 flow",
)
def google_login(
    redirect_to_frontend: bool = Query(default=True),
    redirect: bool = Query(default=False),
) -> OAuthLoginResponse | RedirectResponse:
    """Return or redirect to the Google OAuth 2.0 consent URL."""
    state = create_oauth_state(redirect_to_frontend=redirect_to_frontend)
    try:
        auth_url = get_authorization_url(state=state)
    except GmailConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if redirect:
        return RedirectResponse(url=auth_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
    return OAuthLoginResponse(authorization_url=auth_url, state=state)


@router.get("/google/callback", summary="Handle Google OAuth 2.0 callback")
def google_callback(
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    response_format: str = Query(default="redirect", alias="format"),
    db: Session = Depends(get_db),
):
    """Verify OAuth state, exchange authorization code, and store encrypted refresh token."""
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Google OAuth authorization failed: {error}",
        )
    if not code or not state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing OAuth code or state parameter.",
        )

    try:
        state_payload = verify_oauth_state(state)
        user = exchange_code_and_upsert_user(db=db, code=code)
    except InvalidOAuthStateError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (GmailConfigurationError, TokenEncryptionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except GmailAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    if response_format != "json" and state_payload.get("redirect", True):
        params = urlencode({"connected": "true", "email": user.email})
        return RedirectResponse(
            url=f"{settings.frontend_url.rstrip('/')}/settings?{params}",
            status_code=status.HTTP_302_FOUND,
        )

    return AuthStatusResponse(
        connected=True,
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        last_synced_at=user.last_synced_at,
    )


@router.get("/status", response_model=AuthStatusResponse, summary="Check Gmail connection status")
def auth_status(
    user_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> AuthStatusResponse:
    """Return the current Gmail connection status without exposing any credentials."""
    user = _get_target_user(db, user_id)
    if user is None or not user.encrypted_refresh_token:
        return AuthStatusResponse(connected=False)

    return AuthStatusResponse(
        connected=True,
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        last_synced_at=user.last_synced_at,
    )


@router.post("/disconnect", response_model=DisconnectResponse, summary="Disconnect Gmail account")
def disconnect_gmail(
    user_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
) -> DisconnectResponse:
    """Remove stored encrypted refresh token for the connected Gmail user."""
    user = _get_target_user(db, user_id)
    if user is None or not user.encrypted_refresh_token:
        return DisconnectResponse(disconnected=False, message="No connected Gmail account found.")

    user.encrypted_refresh_token = None
    db.commit()
    return DisconnectResponse(
        disconnected=True,
        message=f"Disconnected Gmail account {user.email}.",
    )
