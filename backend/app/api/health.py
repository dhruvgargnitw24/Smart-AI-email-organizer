from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.database import check_database_connection

router = APIRouter(prefix="/health", tags=["Health"])


class HealthResponse(BaseModel):
    """Response model for service and database health checks."""

    status: str
    app_name: str
    environment: str
    database: str
    database_detail: str


@router.get("", response_model=HealthResponse, summary="Application and database health")
def health_check() -> HealthResponse:
    """Return overall application status along with PostgreSQL connectivity status."""
    db_ok, db_detail = check_database_connection()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        environment=settings.app_env,
        database="connected" if db_ok else "disconnected",
        database_detail=db_detail,
    )


@router.get("/db", response_model=HealthResponse, summary="Strict database readiness check")
def database_health_check() -> JSONResponse | HealthResponse:
    """Return 200 when PostgreSQL is reachable, or 503 when unavailable."""
    db_ok, db_detail = check_database_connection()
    payload = HealthResponse(
        status="ok" if db_ok else "unavailable",
        app_name=settings.app_name,
        environment=settings.app_env,
        database="connected" if db_ok else "disconnected",
        database_detail=db_detail,
    )
    if not db_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload
