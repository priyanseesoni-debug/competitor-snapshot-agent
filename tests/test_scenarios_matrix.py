"""Explicit end-to-end scenario tests covering remaining Section 15 cases."""

import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.agent import AgentLimits, run_research_agent
from app.services.fetch import FetchResult, fetch_webpage
from app.services.llm import LLMResponse, ToolCall
from app.services.search import SearchHit, SearchResponse
from app.services.snapshot import NO_PRICING_MESSAGE, verify_and_normalize_snapshot


class _SeqLLM:
    provider_name = "fake"
    model_name = "gemini-3.5-flash-lite"

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)

    def generate(self, **kwargs):
        return self._responses.pop(0)


def test_scenario_01_well_known_company_full_snapshot() -> None:
    llm = _SeqLLM(
        [
            LLMResponse(tool_calls=[ToolCall("search_web", {"query": "Stripe overview pricing competitors news"})], total_tokens=200),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        "finish_research",
                        {
                            "summary": "Stripe offers payment infrastructure (https://stripe.com).",
                            "missing_info": [],
                            "reason": "evidence_sufficient",
                        },
                    )
                ],
                total_tokens=250,
            ),
        ]
    )
    res = run_research_agent(
        company_name="Stripe",
        website="https://stripe.com",
        llm_client=llm,
        search_fn=lambda q, topic="general": SearchResponse(
            query=q,
            normalized_query=q.lower(),
            results=[
                SearchHit(title="Stripe", url="https://stripe.com", content="Payments API for internet businesses."),
                SearchHit(title="Stripe Pricing", url="https://stripe.com/pricing", content="2.9% + 30c per card charge."),
                SearchHit(title="Stripe vs Adyen", url="https://g2.com/stripe", content="Competitors include Adyen, PayPal, Square."),
            ],
            credits_used=1,
        ),
        fetch_fn=lambda u: FetchResult(url=u, final_url=u, status_code=200, text="Stripe docs"),
    )
    report = verify_and_normalize_snapshot(
        {
            "company_identity": {"name": "Stripe", "website": "https://stripe.com"},
            "company_overview": {
                "status": "Found",
                "summary": "Payment infrastructure platform.",
                "claims": [{"statement": "Provides payments APIs.", "source_urls": ["https://stripe.com"]}],
            },
            "products_services": {
                "status": "Found",
                "items": [{"name": "Stripe Payments", "description": "Online payment processing", "source_urls": ["https://stripe.com"]}],
            },
            "pricing": {
                "status": "Found",
                "summary": "2.9% + 30c per card charge.",
                "claims": [{"statement": "Standard card rate is 2.9% + 30c.", "source_urls": ["https://stripe.com/pricing"]}],
            },
            "target_audience": {
                "status": "Found",
                "summary": "Internet businesses and SaaS companies.",
                "claims": [{"statement": "Serves online businesses.", "source_urls": ["https://stripe.com"]}],
            },
            "competitors": {
                "status": "Found",
                "items": [
                    {"name": "Adyen", "reason": "Enterprise payment rival", "source_urls": ["https://g2.com/stripe"]},
                    {"name": "PayPal", "reason": "Digital payments rival", "source_urls": ["https://g2.com/stripe"]},
                    {"name": "Square", "reason": "SMB commerce rival", "source_urls": ["https://g2.com/stripe"]},
                ],
            },
            "recent_news": {"status": "Not found", "summary": "No recent news checked.", "items": []},
        },
        res,
    )
    assert res.status == "completed"
    assert report["pricing"]["status"] == "Found"
    assert len(report["competitors"]["items"]) == 3


def test_scenario_02_small_company_sparse_info_stops_early() -> None:
    llm = _SeqLLM(
        [
            LLMResponse(tool_calls=[ToolCall("search_web", {"query": "TinyLocalLLC"})], total_tokens=100),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        "finish_research",
                        {
                            "summary": "Very little public information available.",
                            "missing_info": ["Public pricing", "Competitors", "Recent news"],
                            "reason": "insufficient_public_info",
                        },
                    )
                ],
                total_tokens=100,
            ),
        ]
    )
    res = run_research_agent(
        company_name="TinyLocalLLC",
        llm_client=llm,
        search_fn=lambda q, topic="general": SearchResponse(query=q, normalized_query=q.lower(), results=[]),
        fetch_fn=lambda u: FetchResult(url=u, error="Inaccessible"),
    )
    assert res.status == "insufficient_info"
    assert res.searches_used == 1
    assert "Public pricing" in res.missing_info
    report = verify_and_normalize_snapshot({}, res)
    assert report["pricing"]["summary"] == NO_PRICING_MESSAGE


def test_scenario_06_inaccessible_webpage_http_error_handled_gracefully() -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 403
    mock_resp.headers = {}
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("app.services.fetch.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]):
        with patch("app.services.fetch.requests.get", return_value=mock_resp):
            res = fetch_webpage("https://blocked-site.example.com")
            assert not res.ok
            assert res.status_code == 403
            assert "403" in (res.error or "")


def test_scenario_10_search_api_failure_handled_gracefully() -> None:
    attempts = 0

    def failing_search(q: str, topic: str = "general") -> SearchResponse:
        nonlocal attempts
        attempts += 1
        return SearchResponse(query=q, normalized_query=q.lower(), status_code=503, error="Tavily unavailable (503)")

    llm = _SeqLLM(
        [
            LLMResponse(tool_calls=[ToolCall("search_web", {"query": "Acme Corp"})], total_tokens=50),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        "finish_research",
                        {
                            "summary": "Search API was unavailable.",
                            "missing_info": ["All web sources"],
                            "reason": "insufficient_public_info",
                        },
                    )
                ],
                total_tokens=50,
            ),
        ]
    )
    res = run_research_agent(
        company_name="Acme Corp",
        llm_client=llm,
        limits=AgentLimits(max_tool_retries=1),
        search_fn=failing_search,
        fetch_fn=lambda u: FetchResult(url=u, error="Skipped"),
    )
    assert attempts == 2  # initial attempt + 1 allowed transient retry
    assert res.steps[0].status == "failed"
    assert res.status == "insufficient_info"
    assert res.estimated_cost == Decimal("0.000000")
