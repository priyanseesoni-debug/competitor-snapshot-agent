import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_db
from app.main import app
from app.models.monitored_company import MonitoredCompany
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.models.step import Step


class FakeScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)


class FakeSession:
    """Minimal in-memory stand-in for SQLAlchemy Session used in unit tests."""

    def __init__(self) -> None:
        self.runs: dict[uuid.UUID, Run] = {}
        self.steps: dict[uuid.UUID, Step] = {}
        self.snapshots: dict[uuid.UUID, Snapshot] = {}
        self.monitored: dict[uuid.UUID, MonitoredCompany] = {}
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    def commit(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in self._pending:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()
            if getattr(obj, "created_at", None) is None:
                obj.created_at = now
            if isinstance(obj, Run):
                obj.input_tokens = obj.input_tokens or 0
                obj.output_tokens = obj.output_tokens or 0
                obj.total_tokens = obj.total_tokens or 0
                obj.estimated_cost = obj.estimated_cost or Decimal("0.000000")
                self.runs[obj.id] = obj
            elif isinstance(obj, Step):
                self.steps[obj.id] = obj
            elif isinstance(obj, Snapshot):
                self.snapshots[obj.id] = obj
            elif isinstance(obj, MonitoredCompany):
                self.monitored[obj.id] = obj
        self._pending.clear()

    def refresh(self, obj: Any) -> None:
        return None

    def expire_all(self) -> None:
        return None

    def get(self, model: type[Any], entity_id: uuid.UUID) -> Any | None:
        if model is Run:
            return self.runs.get(entity_id)
        if model is Snapshot:
            return self.snapshots.get(entity_id)
        if model is MonitoredCompany:
            return self.monitored.get(entity_id)
        return None

    def scalar(self, stmt: Any) -> Any | None:
        sql = str(stmt)
        if "FROM snapshots" in sql:
            run_id = next(iter(stmt.compile().params.values()), None)
            matches = [s for s in self.snapshots.values() if s.run_id == run_id]
            if not matches:
                return None
            matches.sort(key=lambda s: s.created_at, reverse=True)
            return matches[0].id
        return None

    def scalars(self, stmt: Any) -> FakeScalarResult:
        sql = str(stmt)
        params = list(stmt.compile().params.values())
        if "FROM runs" in sql:
            items = sorted(self.runs.values(), key=lambda r: r.created_at, reverse=True)
            if "runs.parent_run_id IS NULL" in sql:
                items = [r for r in items if getattr(r, "parent_run_id", None) is None]
            elif "runs.parent_run_id =" in sql and params:
                parent_id = params[0]
                items = [r for r in items if getattr(r, "parent_run_id", None) == parent_id]
            if "WHERE runs.status =" in sql or "AND runs.status =" in sql:
                status_val = params[-1] if "runs.parent_run_id =" in sql else params[0]
                items = [r for r in items if r.status == status_val]
            return FakeScalarResult(items)
        if "FROM steps" in sql:
            run_id = params[0] if params else None
            items = [s for s in self.steps.values() if s.run_id == run_id]
            if "steps.step_number >" in sql and len(params) >= 2:
                items = [s for s in items if s.step_number > params[1]]
            items.sort(key=lambda s: s.step_number)
            return FakeScalarResult(items)
        if "FROM monitored_companies" in sql:
            items = sorted(self.monitored.values(), key=lambda m: m.created_at, reverse=True)
            if "monitoring_enabled IS true" in sql:
                items = [m for m in items if m.monitoring_enabled]
            return FakeScalarResult(items)
        return FakeScalarResult([])


@pytest.fixture()
def client_and_db() -> tuple[TestClient, FakeSession]:
    fake_db = FakeSession()

    def _override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield client, fake_db
    finally:
        app.dependency_overrides.clear()


def test_create_list_get_run(client_and_db: tuple[TestClient, FakeSession], monkeypatch: pytest.MonkeyPatch) -> None:
    client, _ = client_and_db
    scheduled: list[uuid.UUID] = []
    monkeypatch.setattr("app.api.runs.execute_research_run", lambda run_id: scheduled.append(run_id))

    resp = client.post("/api/runs", json={"company_name": "  Linear  ", "website": "linear.app"})
    assert resp.status_code == 201
    created = resp.json()
    assert created["company_name"] == "Linear"
    assert created["website"] == "https://linear.app"
    assert created["status"] == "pending"
    assert created["latest_snapshot_id"] is None
    assert scheduled == [uuid.UUID(created["id"])]

    run_id = created["id"]

    list_resp = client.get("/api/runs")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/api/runs/{run_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == run_id


def test_run_validation_rejects_bad_inputs(client_and_db: tuple[TestClient, FakeSession]) -> None:
    client, _ = client_and_db

    assert client.post("/api/runs", json={"company_name": "   "}).status_code == 422
    assert (
        client.post(
            "/api/runs",
            json={"company_name": "Acme", "website": "javascript:alert(1)"},
        ).status_code
        == 422
    )
    assert client.get(f"/api/runs/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/runs/not-a-uuid").status_code == 422


def test_steps_snapshot_and_sse_stream(client_and_db: tuple[TestClient, FakeSession]) -> None:
    client, fake_db = client_and_db
    now = datetime.now(timezone.utc)

    run = Run(
        id=uuid.uuid4(),
        company_name="Stripe",
        website="https://stripe.com",
        status="completed",
        input_tokens=300,
        output_tokens=200,
        total_tokens=500,
        estimated_cost=Decimal("0.000000"),
        stop_reason="evidence_sufficient",
        created_at=now,
        completed_at=now,
    )
    fake_db.runs[run.id] = run

    step = Step(
        id=uuid.uuid4(),
        run_id=run.id,
        step_number=1,
        tool_name="search_web",
        input={"query": "Stripe official website"},
        output={"count": 3},
        tokens=150,
        status="completed",
        created_at=now,
    )
    fake_db.steps[step.id] = step

    snapshot = Snapshot(
        id=uuid.uuid4(),
        run_id=run.id,
        report_data={"company_overview": {"status": "Found", "summary": "Payments platform."}},
        created_at=now,
    )
    fake_db.snapshots[snapshot.id] = snapshot

    # Steps endpoint
    steps_resp = client.get(f"/api/runs/{run.id}/steps")
    assert steps_resp.status_code == 200
    assert len(steps_resp.json()) == 1
    assert steps_resp.json()[0]["tool_name"] == "search_web"

    # Snapshot endpoint
    snap_resp = client.get(f"/api/snapshots/{snapshot.id}")
    assert snap_resp.status_code == 200
    assert snap_resp.json()["report_data"]["company_overview"]["status"] == "Found"
    assert client.get(f"/api/snapshots/{uuid.uuid4()}").status_code == 404

    # Run includes latest_snapshot_id
    run_resp = client.get(f"/api/runs/{run.id}")
    assert run_resp.json()["latest_snapshot_id"] == str(snapshot.id)

    # SSE stream emits status, step, and complete for terminal runs
    stream_resp = client.get(f"/api/runs/{run.id}/stream")
    assert stream_resp.status_code == 200
    assert stream_resp.headers["content-type"].startswith("text/event-stream")
    body = stream_resp.text
    assert "event: status" in body
    assert "event: step" in body
    assert "event: complete" in body
    assert str(snapshot.id) in body


def test_monitored_companies_crud(client_and_db: tuple[TestClient, FakeSession]) -> None:
    client, _ = client_and_db

    create_resp = client.post(
        "/api/monitored-companies",
        json={"company_name": "Notion", "website": "notion.so"},
    )
    assert create_resp.status_code == 201
    company = create_resp.json()
    assert company["website"] == "https://notion.so"
    assert company["monitoring_enabled"] is True

    patch_resp = client.patch(
        f"/api/monitored-companies/{company['id']}",
        json={"monitoring_enabled": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["monitoring_enabled"] is False

    enabled_list = client.get("/api/monitored-companies?enabled_only=true")
    assert enabled_list.status_code == 200
    assert enabled_list.json() == []
