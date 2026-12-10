from pathlib import Path
from typing import List

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    app_name: str = "Smart AI E-mail Organizer"
    app_env: str = "development"
    debug: bool = True

    backend_cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # PostgreSQL database URL
    database_url: str = (
        "postgresql+psycopg2://postgres:postgres@localhost:5432/smart_email_organizer"
    )

    # Security & OAuth token encryption
    token_encryption_key: SecretStr = SecretStr("")
    session_secret_key: SecretStr = SecretStr("change-me-to-a-random-secret-string")

    # Google OAuth 2.0
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = "http://localhost:8000/api/auth/google/callback"
    frontend_url: str = "http://localhost:5173"

    # Configurable LLM provider
    llm_provider: str = "openai"
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = ""

    # ML model artifacts directory
    ml_models_dir: str = str(PROJECT_ROOT / "backend" / "ml" / "artifacts")

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
