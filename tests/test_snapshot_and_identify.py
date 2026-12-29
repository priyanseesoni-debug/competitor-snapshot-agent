import json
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
from app.models.run import Run
from app.models.step import Step
from app.services.agent import AgentResult
from app.services.identify import identify_company
from app.services.llm import LLMResponse
from app.services.search import SearchHit, SearchResponse
from app.services.snapshot import NO_PRICING_MESSAGE, synthesize_snapshot, verify_and_normalize_snapshot


class FakeLLM:
    provider_name = "fake"
    model_name = "gemini-3.5-flash-lite"

    def __init__(self, text: str, tokens: int = 100) -> None:
        self._text = text
        self._tokens = tokens

    def generate(self, **kwargs: Any) -> LLMResponse:
        return LLMResponse(
            text=self._text,
            input_tokens=self._tokens // 2,
            output_tokens=self._tokens - self._tokens // 2,
            total_tokens=self._tokens,
            model_used=self.model_name,
            estimated_cost=Decimal("0.000000"),
        )


def _make_agent_result(sources: list[dict[str, Any]]) -> AgentResult:
    return AgentResult(
        company_name="Acme",
        website="https://acme.com",
        status="completed",
        stop_reason="evidence_sufficient",
        summary="Acme provides B2B workflow software.",
        missing_info=[],
        sources=sources,
        evidence_items=[],
        injection_warnings=[],
        steps=[],
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        model_used="gemini-3.5-flash-lite",
        estimated_cost=Decimal("0.000000"),
        searches_used=2,
        fetches_used=1,
        llm_calls_used=3,
        elapsed_seconds=4.2,
    )


def test_identify_company_ambiguous_name_requires_selection() -> None:
    hits = [
        SearchHit(title="Mercury Banking", url="https://mercury.com", content="Banking for startups."),
        SearchHit(title="Mercury Marine", url="https://www.mercurymarine.com", content="Boat engines."),
    ]
    llm = FakeLLM(
        json.dumps(
            {
                "candidates": [
                    {
                        "name": "Mercury",
                        "website": "https://mercury.com",
                        "domain": "mercury.com",
                        "industry": "Fintech",
                        "location": "San Francisco, CA",
                        "description": "Banking for startups.",
                        "source_url": "https://mercury.com",
                    },
                    {
                        "name": "Mercury Marine",
                        "website": "https://www.mercurymarine.com",
                        "domain": "mercurymarine.com",
                        "industry": "Marine",
                        "location": "Fond du Lac, WI",
                        "description": "Boat engines manufacturer.",
                        "source_url": "https://www.mercurymarine.com",
                    },
                ],
                "notes": "Two distinct companies named Mercury.",
            }
        )
    )
    res = identify_company(
        company_name="Mercury",
        llm_client=llm,
        search_fn=lambda q, max_results=6: SearchResponse(query=q, normalized_query=q.lower(), results=hits),
    )
    assert res.outcome == "awaiting_disambiguation"
    assert len(res.candidates) == 2
    assert res.selected is None


def test_identify_company_single_match_and_no_match() -> None:
    one_hit = [SearchHit(title="Linear", url="https://linear.app", content="Issue tracker.")]
    one_llm = FakeLLM(
        json.dumps(
            {
                "candidates": [
                    {
                        "name": "Linear",
                        "website": "https://linear.app",
                        "domain": "linear.app",
                        "industry": "Software",
                        "description": "Product planning tool.",
                        "source_url": "https://linear.app",
                    }
                ]
            }
        )
    )
    matched = identify_company(
        company_name="Linear",
        llm_client=one_llm,
        search_fn=lambda q, max_results=6: SearchResponse(query=q, normalized_query=q.lower(), results=one_hit),
    )
    assert matched.outcome == "matched"
    assert matched.selected is not None
    assert matched.selected.domain == "linear.app"

    none_res = identify_company(
        company_name="NonExistentZzzCorp999",
        llm_client=FakeLLM(json.dumps({"candidates": []})),
        search_fn=lambda q, max_results=6: SearchResponse(query=q, normalized_query=q.lower(), results=[]),
    )
    assert none_res.outcome == "no_match"


def test_identify_company_anchors_to_supplied_website() -> None:
    res = identify_company(
        company_name="Acme",
        website="https://www.acme.io",
        search_fn=lambda q, max_results=6: SearchResponse(
            query=q,
            normalized_query=q.lower(),
            results=[SearchHit(title="Acme IO", url="https://acme.io", content="Official site")],
        ),
    )
    assert res.outcome == "matched"
    assert res.selected is not None
    assert res.selected.domain == "acme.io"


def test_snapshot_strips_hallucinated_urls_enforces_pricing_and_competitor_cap() -> None:
    sources = [
        {"url": "https://acme.com", "title": "Acme Home", "snippet": "Workflow automation."},
        {"url": "https://g2.com/acme", "title": "G2", "snippet": "Alternatives."},
        {"url": "https://news.example/a", "title": "News A", "snippet": "Pricing $10."},
        {"url": "https://news.example/b", "title": "News B", "snippet": "Pricing $20."},
    ]
    raw_llm_json = {
        "company_identity": {"name": "Acme", "website": "https://acme.com"},
        "company_overview": {
            "status": "Found",
            "summary": "Acme builds workflows.",
            "claims": [
                {"statement": "Acme builds workflows.", "source_urls": ["https://acme.com", "https://fake-url.evil"]},
                {"statement": "Hallucinated claim with no real source.", "source_urls": ["https://invented.example"]},
            ],
        },
        "products_services": {"status": "Found", "items": []},
        "pricing": {"status": "Found", "summary": "Should be replaced", "claims": []},
        "target_audience": {"status": "Not found", "claims": []},
        "competitors": {
            "status": "Found",
            "items": [
                {"name": "Rival 1", "reason": "Direct overlap", "source_urls": ["https://g2.com/acme"]},
                {"name": "Rival 2", "reason": "Similar audience", "source_urls": ["https://g2.com/acme"]},
                {"name": "Invented Rival", "reason": "No link", "source_urls": ["https://not-real.example"]},
            ],
        },
        "recent_news": {"status": "Not found", "items": []},
        "conflicts": [
            {
                "topic": "Pricing",
                "description": "One article reports $10/mo and another reports $20/mo.",
                "source_urls": ["https://news.example/a", "https://news.example/b"],
            }
        ],
        "research_gaps": [],
    }
    report = verify_and_normalize_snapshot(raw_llm_json, _make_agent_result(sources))

    # Hallucinated URL stripped; unsupported claim removed and logged in research_gaps
    assert len(report["company_overview"]["claims"]) == 1
    assert report["company_overview"]["claims"][0]["source_urls"] == ["https://acme.com"]
    assert any("unsupported overview claim" in g.lower() for g in report["research_gaps"])

    # Missing pricing enforces fallback message (and conflict upgrades status to Conflicting!)
    assert report["pricing"]["summary"] == NO_PRICING_MESSAGE
    assert report["pricing"]["status"] == "Conflicting"

    # Only 2 verified competitors kept; status downgraded from Found to Partially found
    assert [c["name"] for c in report["competitors"]["items"]] == ["Rival 1", "Rival 2"]
    assert report["competitors"]["status"] == "Partially found"

    # Both conflict source URLs preserved
    assert len(report["conflicts"][0]["source_urls"]) == 2


def test_synthesize_snapshot_fallback_when_token_budget_exhausted() -> None:
    sources = [{"url": "https://acme.com", "title": "Acme", "snippet": "Workflow SaaS."}]
    report, in_t, out_t, tot_t, _ = synthesize_snapshot(
        _make_agent_result(sources),
        max_remaining_tokens=100,
    )
    assert tot_t == 0
    assert report["pricing"]["summary"] == NO_PRICING_MESSAGE
    assert any("token budget" in g.lower() for g in report["research_gaps"])


def test_select_company_and_rerun_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    from test_api import FakeSession

    fake_db = FakeSession()
    now = datetime.now(timezone.utc)
    run = Run(
        id=uuid.uuid4(),
        company_name="Mercury",
        website=None,
        status="awaiting_disambiguation",
        input_tokens=50,
        output_tokens=40,
        total_tokens=90,
        estimated_cost=Decimal("0.000000"),
        stop_reason="ambiguous_company_name",
        created_at=now,
    )
    fake_db.runs[run.id] = run
    step = Step(
        id=uuid.uuid4(),
        run_id=run.id,
        step_number=1,
        tool_name="identify_company",
        input={"company_name": "Mercury"},
        output={"candidates": [{"name": "Mercury", "website": "https://mercury.com", "domain": "mercury.com"}]},
        tokens=90,
        status="completed",
        created_at=now,
    )
    fake_db.steps[step.id] = step

    triggered: list[tuple[uuid.UUID, bool]] = []
    monkeypatch.setattr(
        "app.api.runs.execute_research_run",
        lambda run_id, skip_disambiguation=False: triggered.append((run_id, skip_disambiguation)),
    )

    app.dependency_overrides[get_db] = lambda: fake_db
    client = TestClient(app)
    try:
        # GET exposes candidates
        get_resp = client.get(f"/api/runs/{run.id}")
        assert get_resp.status_code == 200
        assert len(get_resp.json()["disambiguation_candidates"]) == 1

        # Select company resumes the run skipping disambiguation
        sel_resp = client.post(
            f"/api/runs/{run.id}/select-company",
            json={"company_name": "Mercury", "website": "mercury.com"},
        )
        assert sel_resp.status_code == 200
        assert sel_resp.json()["status"] == "pending"
        assert sel_resp.json()["website"] == "https://mercury.com"
        assert triggered[0] == (run.id, True)

        # Re-run creates a brand new run ID without overwriting original
        rerun_resp = client.post(f"/api/runs/{run.id}/rerun")
        assert rerun_resp.status_code == 201
        new_id = uuid.UUID(rerun_resp.json()["id"])
        assert new_id != run.id
        assert len(fake_db.runs) == 2
        assert triggered[1] == (new_id, True)
    finally:
        app.dependency_overrides.clear()
