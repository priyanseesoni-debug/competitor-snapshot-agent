"""Idempotent seed script providing demo records for Docker / local demos.

Safe to re-run: checks whether the demo company snapshots already exist before
inserting. Never requires live API keys or paid services.
"""

from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_session_factory
from app.models.monitored_company import MonitoredCompany
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.models.step import Step


def seed_demo_data() -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        existing = db.scalar(
            select(Run.id).where(Run.stop_reason == "seeded_demo").limit(1)
        )
        if existing is not None:
            print("Seed data already present — skipping.")
            return

        now = datetime.now(timezone.utc)
        older = now - timedelta(days=30)

        # 1. Baseline older snapshot (allows testing Change Detection offline!)
        old_run = Run(
            id=uuid.uuid4(),
            company_name="ExampleDemo (Linear)",
            website="https://linear.app",
            status="completed",
            input_tokens=800,
            output_tokens=250,
            total_tokens=1050,
            model_used="gemini-3.5-flash-lite",
            estimated_cost=Decimal("0.000000"),
            stop_reason="seeded_demo",
            created_at=older,
            completed_at=older + timedelta(seconds=8),
        )
        db.add(old_run)
        db.flush()
        db.add(
            Snapshot(
                run_id=old_run.id,
                created_at=older + timedelta(seconds=8),
                report_data={
                    "company_identity": {
                        "name": "ExampleDemo (Linear)",
                        "website": "https://linear.app",
                        "domain": "linear.app",
                        "industry": "Software / Project Management",
                        "location": "San Francisco, CA",
                    },
                    "company_overview": {
                        "status": "Found",
                        "summary": "Seeded demo baseline snapshot showing issue tracking for product teams.",
                        "claims": [
                            {
                                "statement": "Linear builds issue tracking and roadmap tools for software teams.",
                                "source_urls": ["https://linear.app"],
                            }
                        ],
                    },
                    "products_services": {
                        "status": "Found",
                        "summary": "Issue tracking and project planning.",
                        "items": [
                            {
                                "name": "Issue Tracking",
                                "description": "Fast keyboard-first issue tracker.",
                                "source_urls": ["https://linear.app"],
                            }
                        ],
                    },
                    "pricing": {
                        "status": "Not found",
                        "summary": "No public pricing information found.",
                        "claims": [],
                    },
                    "target_audience": {
                        "status": "Found",
                        "summary": "Modern software and product engineering teams.",
                        "claims": [
                            {
                                "statement": "Built for high-velocity software teams.",
                                "source_urls": ["https://linear.app"],
                            }
                        ],
                    },
                    "competitors": {
                        "status": "Partially found",
                        "summary": "Seeded example competitors.",
                        "items": [
                            {
                                "name": "Jira",
                                "website": "https://www.atlassian.com/software/jira",
                                "reason": "Widely used issue tracking alternative.",
                                "source_urls": ["https://www.atlassian.com/software/jira"],
                            },
                            {
                                "name": "Shortcut",
                                "website": "https://www.shortcut.com",
                                "reason": "Project management tool for engineering teams.",
                                "source_urls": ["https://www.shortcut.com"],
                            },
                        ],
                    },
                    "recent_news": {"status": "Not found", "summary": "No recent news in baseline.", "items": []},
                    "conflicts": [],
                    "research_gaps": ["Demo seed record — run live research for current public facts."],
                    "sources": [
                        {"url": "https://linear.app", "title": "Linear Official Site", "fetched": True},
                        {"url": "https://www.atlassian.com/software/jira", "title": "Jira", "fetched": False},
                        {"url": "https://www.shortcut.com", "title": "Shortcut", "fetched": False},
                    ],
                    "injection_warnings": [],
                    "stop_reason": "seeded_demo",
                    "metrics": {
                        "searches_used": 2,
                        "fetches_used": 1,
                        "llm_calls_used": 3,
                        "elapsed_seconds": 8.0,
                        "input_tokens": 800,
                        "output_tokens": 250,
                        "total_tokens": 1050,
                        "model_used": "gemini-3.5-flash-lite",
                        "estimated_cost": "0.000000",
                    },
                },
            )
        )

        # 2. Newer demo snapshot with newly discovered pricing + new service
        new_run = Run(
            id=uuid.uuid4(),
            company_name="ExampleDemo (Linear)",
            website="https://linear.app",
            status="completed",
            input_tokens=950,
            output_tokens=320,
            total_tokens=1270,
            model_used="gemini-3.5-flash-lite",
            estimated_cost=Decimal("0.000000"),
            stop_reason="seeded_demo",
            created_at=now,
            completed_at=now + timedelta(seconds=9),
        )
        db.add(new_run)
        db.flush()
        db.add_all(
            [
                Step(
                    run_id=new_run.id,
                    step_number=1,
                    tool_name="identify_company",
                    input={"company_name": "ExampleDemo (Linear)", "website": "https://linear.app"},
                    output={"outcome": "matched", "notes": "Seeded demo identity."},
                    tokens=120,
                    status="completed",
                ),
                Step(
                    run_id=new_run.id,
                    step_number=2,
                    tool_name="search_web",
                    input={"query": "Linear pricing features"},
                    output={"results_count": 3, "note": "Seeded demo step"},
                    tokens=550,
                    status="completed",
                ),
                Step(
                    run_id=new_run.id,
                    step_number=3,
                    tool_name="finish_research",
                    input={"reason": "evidence_sufficient"},
                    output={"summary_preview": "Seeded demo snapshot generated."},
                    tokens=600,
                    status="completed",
                ),
            ]
        )
        db.add(
            Snapshot(
                run_id=new_run.id,
                created_at=now + timedelta(seconds=9),
                report_data={
                    "company_identity": {
                        "name": "ExampleDemo (Linear)",
                        "website": "https://linear.app",
                        "domain": "linear.app",
                        "industry": "Software / Project Management",
                        "location": "San Francisco, CA",
                    },
                    "company_overview": {
                        "status": "Found",
                        "summary": "Seeded demo snapshot showing product planning and issue tracking.",
                        "claims": [
                            {
                                "statement": "Linear builds issue tracking and roadmap tools for software teams.",
                                "source_urls": ["https://linear.app"],
                            }
                        ],
                    },
                    "products_services": {
                        "status": "Found",
                        "summary": "Issue tracking, cycles, and roadmaps.",
                        "items": [
                            {
                                "name": "Issue Tracking",
                                "description": "Fast keyboard-first issue tracker.",
                                "source_urls": ["https://linear.app"],
                            },
                            {
                                "name": "Product Roadmaps",
                                "description": "High-level timeline and initiative planning.",
                                "source_urls": ["https://linear.app"],
                            },
                        ],
                    },
                    "pricing": {
                        "status": "Found",
                        "summary": "Tiered SaaS pricing including a Free plan (see official pricing page).",
                        "claims": [
                            {
                                "statement": "Offers Free and paid team tiers listed on the public pricing page.",
                                "source_urls": ["https://linear.app/pricing"],
                            }
                        ],
                    },
                    "target_audience": {
                        "status": "Found",
                        "summary": "Modern software and product engineering teams.",
                        "claims": [
                            {
                                "statement": "Built for high-velocity software teams.",
                                "source_urls": ["https://linear.app"],
                            }
                        ],
                    },
                    "competitors": {
                        "status": "Partially found",
                        "summary": "Seeded example competitors.",
                        "items": [
                            {
                                "name": "Jira",
                                "website": "https://www.atlassian.com/software/jira",
                                "reason": "Widely used issue tracking alternative.",
                                "source_urls": ["https://www.atlassian.com/software/jira"],
                            },
                            {
                                "name": "Shortcut",
                                "website": "https://www.shortcut.com",
                                "reason": "Project management tool for engineering teams.",
                                "source_urls": ["https://www.shortcut.com"],
                            },
                        ],
                    },
                    "recent_news": {
                        "status": "Not found",
                        "summary": "Run live research for up-to-date news.",
                        "items": [],
                    },
                    "conflicts": [],
                    "research_gaps": ["Seeded demo record — run live research for real-time news and pricing."],
                    "sources": [
                        {"url": "https://linear.app", "title": "Linear Official Site", "fetched": True},
                        {"url": "https://linear.app/pricing", "title": "Linear Pricing", "fetched": True},
                        {"url": "https://www.atlassian.com/software/jira", "title": "Jira", "fetched": False},
                        {"url": "https://www.shortcut.com", "title": "Shortcut", "fetched": False},
                    ],
                    "injection_warnings": [],
                    "stop_reason": "seeded_demo",
                    "metrics": {
                        "searches_used": 2,
                        "fetches_used": 2,
                        "llm_calls_used": 3,
                        "elapsed_seconds": 9.0,
                        "input_tokens": 950,
                        "output_tokens": 320,
                        "total_tokens": 1270,
                        "model_used": "gemini-3.5-flash-lite",
                        "estimated_cost": "0.000000",
                    },
                },
            )
        )

        # 3. Monitored company entry
        db.add(
            MonitoredCompany(
                company_name="ExampleDemo (Linear)",
                website="https://linear.app",
                monitoring_enabled=True,
                last_run_at=now,
                next_run_at=now + timedelta(days=30),
            )
        )
        db.commit()
        print("Seeded 2 demo snapshots (baseline + current) and 1 monitored company.")


if __name__ == "__main__":
    seed_demo_data()
