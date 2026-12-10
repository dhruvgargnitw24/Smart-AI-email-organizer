import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict

from cryptography.fernet import Fernet, InvalidToken

from backend.app.config import settings


class TokenEncryptionError(Exception):
    """Raised when encrypting or decrypting an OAuth token fails."""


class InvalidOAuthStateError(Exception):
    """Raised when an OAuth state token is invalid or expired."""


def _get_fernet() -> Fernet:
    key = settings.token_encryption_key.get_secret_value().strip()
    if not key:
        raise TokenEncryptionError(
            "TOKEN_ENCRYPTION_KEY is not configured. Generate a Fernet key in .env."
        )
    try:
        return Fernet(key.encode("utf-8"))
    except Exception as exc:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key.") from exc


def encrypt_token(plain_token: str) -> str:
    """Encrypt a sensitive OAuth token using Fernet symmetric encryption."""
    if not plain_token:
        raise TokenEncryptionError("Cannot encrypt an empty token.")
    fernet = _get_fernet()
    return fernet.encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a previously encrypted OAuth token."""
    if not encrypted_token:
        raise TokenEncryptionError("No encrypted token stored.")
    fernet = _get_fernet()
    try:
        return fernet.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise TokenEncryptionError("Stored OAuth token could not be decrypted.") from exc


def create_oauth_state(redirect_to_frontend: bool = True) -> str:
    """Create an HMAC-SHA256 signed OAuth state payload."""
    payload = {
        "nonce": secrets.token_urlsafe(16),
        "iat": int(time.time()),
        "redirect": redirect_to_frontend,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("utf-8").rstrip("=")
    secret = settings.session_secret_key.get_secret_value().encode("utf-8")
    sig = hmac.new(secret, encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def verify_oauth_state(state: str, max_age_seconds: int = 600) -> Dict[str, Any]:
    """Verify an OAuth state signature and expiration window."""
    if not state or "." not in state:
        raise InvalidOAuthStateError("Malformed OAuth state parameter.")
    encoded, provided_sig = state.rsplit(".", 1)
    secret = settings.session_secret_key.get_secret_value().encode("utf-8")
    expected_sig = hmac.new(secret, encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise InvalidOAuthStateError("Invalid OAuth state signature.")

    padding = "=" * (-len(encoded) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(encoded + padding).decode("utf-8"))
    except Exception as exc:
        raise InvalidOAuthStateError("Corrupted OAuth state payload.") from exc

    issued_at = payload.get("iat")
    if not isinstance(issued_at, int) or (time.time() - issued_at) > max_age_seconds:
        raise InvalidOAuthStateError("OAuth state has expired. Please try connecting again.")
    return payload
