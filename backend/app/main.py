import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.app.config import settings
from backend.app.database import check_database_connection
from backend.app.api import auth, dashboard, emails, events, health, ml, suggestions, tasks
from backend.app.utils.logging_config import setup_logging

setup_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Run startup diagnostics and shutdown cleanup."""
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)
    db_ok, db_detail = check_database_connection()
    if db_ok:
        logger.info("PostgreSQL check succeeded: %s", db_detail)
    else:
        logger.warning(
            "PostgreSQL is not reachable on startup (%s). "
            "Check DATABASE_URL and ensure PostgreSQL is running.",
            db_detail,
        )
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Local full-stack AI-powered email organizer backend.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.backend_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Return a sanitized error response for unhandled database errors."""
    logger.exception("Database error encountered: %s", exc.__class__.__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "A database error occurred."},
    )


@app.exception_handler(Exception)
async def general_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    """Return a sanitized error response for unexpected server errors."""
    logger.exception("Unhandled error encountered: %s", exc.__class__.__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected internal server error occurred."},
    )


app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(emails.router, prefix="/api")
app.include_router(ml.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(suggestions.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    """Root endpoint confirming the API server is running."""
    return {
        "name": settings.app_name,
        "status": "running",
        "docs": "/docs",
    }
