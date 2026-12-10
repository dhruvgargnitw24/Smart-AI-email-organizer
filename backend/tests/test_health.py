from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api import health as health_router

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "running"
    assert data["docs"] == "/docs"


def test_health_endpoint_when_db_connected(monkeypatch) -> None:
    monkeypatch.setattr(
        health_router,
        "check_database_connection",
        lambda: (True, "PostgreSQL connection healthy"),
    )
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_db_readiness_endpoint_when_db_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        health_router,
        "check_database_connection",
        lambda: (False, "Database connection failed: OperationalError"),
    )
    response = client.get("/api/health/db")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "unavailable"
    assert data["database"] == "disconnected"
