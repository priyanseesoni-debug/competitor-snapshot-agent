"""Competitor comparison and snapshot change-detection API endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.services.agent import AgentLimits, run_research_agent
from app.services.changes import detect_snapshot_changes
from app.services.comparison import build_comparison_table, get_suggested_competitors
from app.services.snapshot import synthesize_snapshot

router = APIRouter(prefix="/api/snapshots", tags=["comparison-and-changes"])

# Per-competitor budget: 3 competitors x 25,000 = 75,000 max total budget.
# Reserves 5,000 tokens per competitor so final snapshot synthesis completes cleanly.
COMPETITOR_SYNTHESIS_RESERVE = 5000
COMPARISON_LIMITS = AgentLimits(
    max_agent_steps=10,
    max_llm_calls=8,
    max_search_requests=5,
    max_webpage_fetches=3,
    max_cumulative_tokens=25000,
    max_execution_seconds=120,
    max_tool_retries=1,
)


class CompetitorSelection(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    website: str | None = Field(default=None, max_length=512)
    snapshot_id: uuid.UUID | None = None


class CompareRequest(BaseModel):
    competitors: list[CompetitorSelection] = Field(..., min_length=1, max_length=3)


@router.get("/{snapshot_id}/suggested-competitors")
def suggested_competitors(
    snapshot_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return suggested competitors extracted from a primary snapshot."""
    snapshot = db.get(Snapshot, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found.")
    return {
        "snapshot_id": str(snapshot.id),
        "primary_company": (snapshot.report_data.get("company_identity") or {}).get("name"),
        "competitors": get_suggested_competitors(snapshot.report_data),
    }


@router.post("/{snapshot_id}/compare")
def compare_competitors(
    snapshot_id: uuid.UUID,
    payload: CompareRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Research up to 3 competitors by reusing the existing agent loop and return a table."""
    primary_snapshot = db.get(Snapshot, snapshot_id)
    if primary_snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found.")

    primary_run = db.get(Run, primary_snapshot.run_id)
    primary_name = (
        (primary_snapshot.report_data.get("company_identity") or {}).get("name")
        or (primary_run.company_name if primary_run else "Primary Company")
    )
    primary_entry = {
        "name": primary_name,
        "website": (primary_snapshot.report_data.get("company_identity") or {}).get("website"),
        "run_id": str(primary_snapshot.run_id),
        "snapshot_id": str(primary_snapshot.id),
        "report_data": primary_snapshot.report_data,
    }

    competitor_entries: list[dict[str, Any]] = []
    for comp in payload.competitors[:3]:
        # Reuse existing snapshot if user passed snapshot_id (saves free-tier quota!)
        if comp.snapshot_id is not None:
            existing_snap = db.get(Snapshot, comp.snapshot_id)
            if existing_snap is not None:
                competitor_entries.append(
                    {
                        "name": comp.name.strip(),
                        "website": comp.website or (existing_snap.report_data.get("company_identity") or {}).get("website"),
                        "run_id": str(existing_snap.run_id),
                        "snapshot_id": str(existing_snap.id),
                        "report_data": existing_snap.report_data,
                    }
                )
                continue

        # Reuse the SAME manual agent loop and synthesizer (no separate competitor agents).
        # Link each competitor run to the primary company's run via `parent_run_id` so it
        # nests cleanly under the company on the Dashboard and rolls up token usage!
        comp_run = Run(
            parent_run_id=primary_snapshot.run_id,
            company_name=comp.name.strip(),
            website=comp.website.strip() if comp.website else None,
            status="running",
        )
        db.add(comp_run)
        db.commit()
        db.refresh(comp_run)

        # Reuse the SAME manual agent loop and synthesizer (no separate competitor agents)
        loop_limits = AgentLimits(
            max_agent_steps=COMPARISON_LIMITS.max_agent_steps,
            max_llm_calls=COMPARISON_LIMITS.max_llm_calls,
            max_search_requests=COMPARISON_LIMITS.max_search_requests,
            max_webpage_fetches=COMPARISON_LIMITS.max_webpage_fetches,
            max_cumulative_tokens=COMPARISON_LIMITS.max_cumulative_tokens - COMPETITOR_SYNTHESIS_RESERVE,
            max_execution_seconds=COMPARISON_LIMITS.max_execution_seconds,
            max_tool_retries=COMPARISON_LIMITS.max_tool_retries,
        )
        agent_res = run_research_agent(
            company_name=comp_run.company_name,
            website=comp_run.website,
            limits=loop_limits,
        )
        remaining = max(0, COMPARISON_LIMITS.max_cumulative_tokens - agent_res.total_tokens)
        report_data, *_ = synthesize_snapshot(agent_res, max_remaining_tokens=remaining)

        comp_run.status = agent_res.status
        comp_run.stop_reason = agent_res.stop_reason
        comp_run.input_tokens = agent_res.input_tokens
        comp_run.output_tokens = agent_res.output_tokens
        comp_run.total_tokens = agent_res.total_tokens
        comp_run.model_used = agent_res.model_used
        comp_run.estimated_cost = agent_res.estimated_cost
        comp_run.completed_at = datetime.now(timezone.utc)

        comp_snap = Snapshot(run_id=comp_run.id, report_data=report_data)
        db.add(comp_snap)
        db.commit()
        db.refresh(comp_snap)

        competitor_entries.append(
            {
                "name": comp_run.company_name,
                "website": comp_run.website,
                "run_id": str(comp_run.id),
                "snapshot_id": str(comp_snap.id),
                "report_data": report_data,
                "input_tokens": comp_run.input_tokens,
                "output_tokens": comp_run.output_tokens,
                "total_tokens": comp_run.total_tokens,
                "estimated_cost": str(comp_run.estimated_cost),
                "status": comp_run.status,
                "stop_reason": comp_run.stop_reason,
            }
        )

    # Persist rolled-up competitor analysis token usage into the PRIMARY snapshot so the
    # main snapshot displays both primary tokens, competitor tokens, and the combined total.
    primary_metrics = (primary_snapshot.report_data or {}).get("metrics") or {}
    primary_in = int(primary_metrics.get("input_tokens") or (primary_run.input_tokens if primary_run else 0))
    primary_out = int(primary_metrics.get("output_tokens") or (primary_run.output_tokens if primary_run else 0))
    primary_total = int(primary_metrics.get("total_tokens") or (primary_run.total_tokens if primary_run else 0))

    comp_breakdown = [
        {
            "name": e["name"],
            "run_id": e["run_id"],
            "snapshot_id": e["snapshot_id"],
            "input_tokens": int(e.get("input_tokens") or 0),
            "output_tokens": int(e.get("output_tokens") or 0),
            "total_tokens": int(e.get("total_tokens") or 0),
            "estimated_cost": str(e.get("estimated_cost") or "0.000000"),
            "status": e.get("status") or "completed",
            "stop_reason": e.get("stop_reason") or "",
        }
        for e in competitor_entries
    ]
    comp_total_in = sum(b["input_tokens"] for b in comp_breakdown)
    comp_total_out = sum(b["output_tokens"] for b in comp_breakdown)
    comp_total_tokens = sum(b["total_tokens"] for b in comp_breakdown)

    usage_rollup = {
        "primary_input_tokens": primary_in,
        "primary_output_tokens": primary_out,
        "primary_total_tokens": primary_total,
        "competitor_input_tokens": comp_total_in,
        "competitor_output_tokens": comp_total_out,
        "competitor_total_tokens": comp_total_tokens,
        "combined_total_tokens": primary_total + comp_total_tokens,
        "competitors": comp_breakdown,
    }

    updated_report = dict(primary_snapshot.report_data or {})
    updated_report["competitor_analysis_usage"] = usage_rollup
    primary_snapshot.report_data = updated_report
    flag_modified(primary_snapshot, "report_data")
    db.commit()

    table = build_comparison_table(primary_entry, competitor_entries)
    table["token_usage"] = usage_rollup
    return table


@router.get("/{snapshot_id}/changes")
def get_snapshot_changes(
    snapshot_id: uuid.UUID,
    compare_to: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compare a snapshot against the previous snapshot for the same company."""
    new_snap = db.get(Snapshot, snapshot_id)
    if new_snap is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found.")

    if compare_to is not None:
        old_snap = db.get(Snapshot, compare_to)
        if old_snap is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Baseline snapshot not found.",
            )
    else:
        new_run = db.get(Run, new_snap.run_id)
        if new_run is None:
            return {"has_previous": False, "message": "No previous snapshot found."}
        old_snap = db.scalar(
            select(Snapshot)
            .join(Run, Snapshot.run_id == Run.id)
            .where(
                func.lower(Run.company_name) == new_run.company_name.lower(),
                Snapshot.created_at < new_snap.created_at,
                Snapshot.id != new_snap.id,
            )
            .order_by(desc(Snapshot.created_at))
            .limit(1)
        )
        if old_snap is None:
            return {
                "has_previous": False,
                "snapshot_id": str(new_snap.id),
                "company_name": new_run.company_name,
                "message": "No earlier snapshot found for this company yet. Re-run research later to detect changes.",
            }

    diff = detect_snapshot_changes(
        old_snap.report_data,
        new_snap.report_data,
        old_snapshot_id=str(old_snap.id),
        new_snapshot_id=str(new_snap.id),
        old_created_at=old_snap.created_at.isoformat() if old_snap.created_at else None,
        new_created_at=new_snap.created_at.isoformat() if new_snap.created_at else None,
    )
    diff["has_previous"] = True
    return diff
