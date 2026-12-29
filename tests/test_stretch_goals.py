import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.changes import detect_snapshot_changes
from app.services.comparison import build_comparison_table, get_suggested_competitors


def _sample_report(
    name: str,
    *,
    overview_status: str = "Found",
    overview_summary: str = "B2B SaaS platform.",
    pricing_status: str = "Found",
    pricing_summary: str = "Starter $20/mo.",
    services: list[dict] | None = None,
    news: list[dict] | None = None,
    url: str = "https://example.com",
) -> dict:
    return {
        "company_identity": {"name": name, "website": url},
        "company_overview": {
            "status": overview_status,
            "summary": overview_summary,
            "claims": [{"statement": overview_summary, "source_urls": [url]}] if overview_status == "Found" else [],
        },
        "products_services": {
            "status": "Found" if services else "Not found",
            "summary": "Core products." if services else "None found.",
            "items": services or [],
        },
        "pricing": {
            "status": pricing_status,
            "summary": pricing_summary,
            "claims": [{"statement": pricing_summary, "source_urls": [url]}] if pricing_status == "Found" else [],
        },
        "target_audience": {
            "status": "Found",
            "summary": "Product and engineering teams.",
            "claims": [{"statement": "Product and engineering teams.", "source_urls": [url]}],
        },
        "competitors": {
            "status": "Partially found",
            "items": [
                {"name": "Rival A", "website": "https://rivala.com", "reason": "Overlap", "source_urls": [url]},
                {"name": "Rival B", "website": "https://rivalb.com", "reason": "Overlap", "source_urls": [url]},
            ],
        },
        "recent_news": {"status": "Found" if news else "Not found", "summary": "", "items": news or []},
    }


def test_comparison_handles_two_competitors_without_inventing_third() -> None:
    primary_report = _sample_report("Linear", url="https://linear.app")
    suggested = get_suggested_competitors(primary_report)
    assert len(suggested) == 2

    table = build_comparison_table(
        {"name": "Linear", "website": "https://linear.app", "run_id": "r0", "snapshot_id": "s0", "report_data": primary_report},
        [
            {"name": "Rival A", "website": "https://rivala.com", "run_id": "r1", "snapshot_id": "s1", "report_data": _sample_report("Rival A", url="https://rivala.com")},
            {"name": "Rival B", "website": "https://rivalb.com", "run_id": "r2", "snapshot_id": "s2", "report_data": _sample_report("Rival B", url="https://rivalb.com")},
        ],
    )
    assert table["competitors_compared"] == 2
    assert len(table["columns"]) == 3  # Primary + 2 rivals (NO invented 3rd!)
    assert [row["key"] for row in table["rows"]] == [
        "company_overview",
        "services",
        "pricing",
        "target_audience",
        "key_strengths",
        "recent_news",
    ]
    # Every overview cell retains source URLs
    assert table["rows"][0]["cells"][1]["source_urls"] == ["https://rivala.com"]


def test_change_detection_distinguishes_newly_discovered_vs_pricing_change() -> None:
    old_r = _sample_report(
        "Acme",
        pricing_status="Not found",
        pricing_summary="No public pricing information found.",
        services=[{"name": "Core App", "description": "Main tool", "source_urls": ["https://acme.com"]}],
        url="https://acme.com",
    )
    new_r = _sample_report(
        "Acme",
        pricing_status="Found",
        pricing_summary="Pro plan $49/mo.",
        services=[
            {"name": "Core App", "description": "Main tool", "source_urls": ["https://acme.com"]},
            {"name": "AI Copilot", "description": "New addon", "source_urls": ["https://acme.com/ai"]},
        ],
        news=[
            {
                "title": "Series B Announced",
                "date": "2026-12-01",
                "summary": "Raised $50M.",
                "source_urls": ["https://acme.com/news"],
            }
        ],
        url="https://acme.com",
    )
    diff = detect_snapshot_changes(
        old_r,
        new_r,
        old_created_at="2026-11-01T00:00:00Z",
        new_created_at="2026-12-01T00:00:00Z",
    )
    assert diff["no_meaningful_changes"] is False
    # Pricing was NOT found before -> must be newly_discovered, NOT pricing_changes!
    assert any(d["section"] == "Public Pricing" for d in diff["newly_discovered"])
    assert diff["pricing_changes"] == []
    assert [s["name"] for s in diff["new_services"]] == ["AI Copilot"]
    assert [n["title"] for n in diff["new_announcements"]] == ["Series B Announced"]


def test_change_detection_flags_actual_pricing_change_and_no_change() -> None:
    r1 = _sample_report("Acme", pricing_summary="Starter $20/mo.", url="https://acme.com/pricing")
    r2 = _sample_report("Acme", pricing_summary="Starter $30/mo.", url="https://acme.com/pricing")

    changed = detect_snapshot_changes(
        r1,
        r2,
        old_created_at="2026-11-01T00:00:00Z",
        new_created_at="2026-12-01T00:00:00Z",
    )
    assert len(changed["pricing_changes"]) == 1
    assert changed["pricing_changes"][0]["previous"] == "Starter $20/mo."
    assert changed["pricing_changes"][0]["current"] == "Starter $30/mo."
    assert changed["pricing_changes"][0]["current_source_urls"] == ["https://acme.com/pricing"]

    same = detect_snapshot_changes(
        r1,
        r1,
        old_created_at="2026-11-01T00:00:00Z",
        new_created_at="2026-12-01T00:00:00Z",
    )
    assert same["no_meaningful_changes"] is True
