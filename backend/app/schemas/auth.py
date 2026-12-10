from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OAuthLoginResponse(BaseModel):
    """Google OAuth 2.0 authorization URL response."""

    authorization_url: str
    state: str


class AuthStatusResponse(BaseModel):
    """Safe Gmail connection status without exposing any tokens."""

    connected: bool
    user_id: Optional[int] = None
    name: Optional[str] = None
    email: Optional[str] = None
    last_synced_at: Optional[datetime] = None


class DisconnectResponse(BaseModel):
    """Result of disconnecting a user's Gmail credentials."""

    disconnected: bool
    message: str
