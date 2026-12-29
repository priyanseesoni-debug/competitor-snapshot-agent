import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import models as _models  # noqa: F401  (registers ORM models on Base.metadata)
from app.core.database import Base, normalize_database_url
from app.main import app


def test_root_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["docs"] == "/docs"
    assert data["health"] == "/api/health"


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "competitor-snapshot-agent"
    assert "database_configured" in data


def test_normalize_database_url() -> None:
    assert (
        normalize_database_url("postgres://u:p@h/db?sslmode=require")
        == "postgresql+psycopg://u:p@h/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@h/db?sslmode=require")
        == "postgresql+psycopg://u:p@h/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@h/db?sslmode=require")
        == "postgresql+psycopg://u:p@h/db?sslmode=require"
    )


def test_orm_models_registered() -> None:
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {"runs", "steps", "snapshots", "monitored_companies"}

    # Verify foreign keys link steps and snapshots to runs
    step_fks = {fk.target_fullname for fk in Base.metadata.tables["steps"].foreign_keys}
    snapshot_fks = {fk.target_fullname for fk in Base.metadata.tables["snapshots"].foreign_keys}
    assert "runs.id" in step_fks
    assert "runs.id" in snapshot_fks
