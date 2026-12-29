"""Monthly scheduled monitoring runner (invoked by GitHub Actions or CLI).

Usage:
    .\\backend\\.venv\\Scripts\\python.exe backend\\scripts\\run_monthly_monitor.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import desc, func, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_session_factory
from app.models.monitored_company import MonitoredCompany
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.services.changes import detect_snapshot_changes
from app.services.runner import execute_research_run


def run_monthly_monitor() -> list[dict[str, object]]:
    """Re-run all enabled monitored companies and generate change reports."""
    reports: list[dict[str, object]] = []
    session_factory = get_session_factory()

    with session_factory() as db:
        companies = db.scalars(
            select(MonitoredCompany).where(MonitoredCompany.monitoring_enabled.is_(True))
        ).all()

        for company in companies:
            prior_snap = db.scalar(
                select(Snapshot)
                .join(Run, Snapshot.run_id == Run.id)
                .where(func.lower(Run.company_name) == company.company_name.lower())
                .order_by(desc(Snapshot.created_at))
                .limit(1)
            )

            new_run = Run(
                company_name=company.company_name,
                website=company.website,
                status="pending",
            )
            db.add(new_run)
            db.commit()
            db.refresh(new_run)

            execute_research_run(new_run.id, skip_disambiguation=bool(new_run.website))

            db.expire_all()
            new_snap = db.scalar(
                select(Snapshot)
                .where(Snapshot.run_id == new_run.id)
                .order_by(desc(Snapshot.created_at))
                .limit(1)
            )

            now = datetime.now(timezone.utc)
            company.last_run_at = now
            company.next_run_at = now + timedelta(days=30)
            db.commit()

            entry: dict[str, object] = {
                "company_name": company.company_name,
                "new_run_id": str(new_run.id),
                "new_snapshot_id": str(new_snap.id) if new_snap else None,
            }
            if prior_snap and new_snap:
                entry["changes"] = detect_snapshot_changes(
                    prior_snap.report_data,
                    new_snap.report_data,
                    old_snapshot_id=str(prior_snap.id),
                    new_snapshot_id=str(new_snap.id),
                    old_created_at=prior_snap.created_at.isoformat(),
                    new_created_at=new_snap.created_at.isoformat(),
                )
            else:
                entry["changes"] = {"note": "Initial baseline snapshot captured."}
            reports.append(entry)

    return reports


if __name__ == "__main__":
    summary = run_monthly_monitor()
    print(json.dumps(summary, indent=2))
