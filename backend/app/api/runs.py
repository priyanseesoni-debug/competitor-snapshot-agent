import asyncio
import json
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.models.step import Step
from app.schemas.runs import (
    CompetitorRunSummary,
    RunCreateRequest,
    RunResponse,
    SelectCompanyRequest,
    StepResponse,
)
from app.services.runner import execute_research_run

router = APIRouter(prefix="/api/runs", tags=["runs"])

TERMINAL_RUN_STATUSES = {
    "completed",
    "completed_with_limits",
    "completed_partial_error",
    "failed",
    "insufficient_info",
    "awaiting_disambiguation",
}


def _to_run_response(run: Run, db: Session, *, include_children: bool = True) -> RunResponse:
    latest_snapshot_id = db.scalar(
        select(Snapshot.id)
        .where(Snapshot.run_id == run.id)
        .order_by(desc(Snapshot.created_at))
        .limit(1)
    )
    candidates = None
    if run.status == "awaiting_disambiguation":
        ident_steps = db.scalars(
            select(Step)
            .where(Step.run_id == run.id)
            .order_by(Step.step_number)
        ).all()
        for step in ident_steps:
            if step.tool_name == "identify_company" and isinstance(step.output, dict):
                raw_candidates = step.output.get("candidates")
                if isinstance(raw_candidates, list):
                    candidates = raw_candidates

    competitor_runs: list[CompetitorRunSummary] = []
    competitor_tokens = 0
    if include_children and getattr(run, "parent_run_id", None) is None:
        child_runs = db.scalars(
            select(Run)
            .where(Run.parent_run_id == run.id)
            .order_by(desc(Run.created_at))
        ).all()
        for child in child_runs:
            child_snap_id = db.scalar(
                select(Snapshot.id)
                .where(Snapshot.run_id == child.id)
                .order_by(desc(Snapshot.created_at))
                .limit(1)
            )
            competitor_tokens += child.total_tokens or 0
            competitor_runs.append(
                CompetitorRunSummary(
                    id=child.id,
                    company_name=child.company_name,
                    website=child.website,
                    status=child.status,
                    input_tokens=child.input_tokens,
                    output_tokens=child.output_tokens,
                    total_tokens=child.total_tokens,
                    estimated_cost=child.estimated_cost,
                    stop_reason=child.stop_reason,
                    created_at=child.created_at,
                    completed_at=child.completed_at,
                    latest_snapshot_id=child_snap_id,
                )
            )

    return RunResponse(
        id=run.id,
        parent_run_id=getattr(run, "parent_run_id", None),
        company_name=run.company_name,
        website=run.website,
        status=run.status,
        input_tokens=run.input_tokens,
        output_tokens=run.output_tokens,
        total_tokens=run.total_tokens,
        competitor_tokens=competitor_tokens,
        combined_total_tokens=(run.total_tokens or 0) + competitor_tokens,
        model_used=run.model_used,
        estimated_cost=run.estimated_cost,
        stop_reason=run.stop_reason,
        created_at=run.created_at,
        completed_at=run.completed_at,
        latest_snapshot_id=latest_snapshot_id,
        disambiguation_candidates=candidates,
        competitor_runs=competitor_runs,
    )


def _format_sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@router.post("", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
def create_run(
    payload: RunCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunResponse:
    """Create a new research run and schedule the agent as a background task.

    Each re-run always creates a fresh record rather than overwriting history.
    """
    run = Run(
        company_name=payload.company_name,
        website=payload.website,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(execute_research_run, run.id)
    return _to_run_response(run, db)


@router.get("", response_model=list[RunResponse])
def list_runs(
    status_filter: str | None = Query(default=None, alias="status"),
    include_competitors: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[RunResponse]:
    """List saved research runs newest-first.

    By default, competitor comparison runs are nested under their parent company
    run rather than shown as standalone top-level rows.
    """
    stmt = select(Run).order_by(desc(Run.created_at)).offset(offset).limit(limit)
    if not include_competitors:
        stmt = stmt.where(Run.parent_run_id.is_(None))
    if status_filter:
        stmt = stmt.where(Run.status == status_filter)
    runs = db.scalars(stmt).all()
    return [_to_run_response(run, db) for run in runs]


@router.get("/{run_id}", response_model=RunResponse)
def get_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunResponse:
    """Retrieve a single research run by ID."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    return _to_run_response(run, db)


@router.post("/{run_id}/select-company", response_model=RunResponse)
def select_disambiguated_company(
    run_id: uuid.UUID,
    payload: SelectCompanyRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunResponse:
    """Confirm the intended company after disambiguation and resume research."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    if run.status != "awaiting_disambiguation":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Run is not awaiting disambiguation (current status: {run.status}).",
        )
    run.company_name = payload.company_name
    run.website = payload.website
    run.status = "pending"
    run.stop_reason = None
    db.commit()
    db.refresh(run)
    background_tasks.add_task(execute_research_run, run.id, skip_disambiguation=True)
    return _to_run_response(run, db)


@router.post("/{run_id}/rerun", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
def rerun_research(
    run_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunResponse:
    """Re-run research for an existing company, always creating a NEW run row."""
    original = db.get(Run, run_id)
    if original is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    new_run = Run(
        company_name=original.company_name,
        website=original.website,
        status="pending",
    )
    db.add(new_run)
    db.commit()
    db.refresh(new_run)
    background_tasks.add_task(execute_research_run, new_run.id, skip_disambiguation=bool(new_run.website))
    return _to_run_response(new_run, db)


@router.get("/{run_id}/steps", response_model=list[StepResponse])
def get_run_steps(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[StepResponse]:
    """Return ordered agent execution steps for a research run."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    steps = db.scalars(
        select(Step).where(Step.run_id == run_id).order_by(Step.step_number)
    ).all()
    return [StepResponse.model_validate(step) for step in steps]


@router.get("/{run_id}/stream")
async def stream_run(
    run_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream live run status and recorded steps using Server-Sent Events (SSE).

    Reading persisted rows from PostgreSQL makes streaming resilient to reconnects:
    clients receive any already-recorded steps followed by new updates until the
    run reaches a terminal status.
    """
    initial_run = db.get(Run, run_id)
    if initial_run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")

    async def event_generator() -> AsyncGenerator[str, None]:
        last_step_number = 0
        last_status: str | None = None
        last_total_tokens: int | None = None
        max_wait_seconds = settings.max_execution_seconds + 15
        elapsed = 0.0
        poll_interval = 1.0

        while elapsed <= max_wait_seconds:
            if await request.is_disconnected():
                break

            db.expire_all()
            run = db.get(Run, run_id)
            if run is None:
                yield _format_sse("error", {"detail": "Run not found."})
                break

            if run.status != last_status or run.total_tokens != last_total_tokens:
                last_status = run.status
                last_total_tokens = run.total_tokens
                yield _format_sse(
                    "status",
                    {
                        "run_id": str(run.id),
                        "status": run.status,
                        "total_tokens": run.total_tokens,
                        "input_tokens": run.input_tokens,
                        "output_tokens": run.output_tokens,
                        "estimated_cost": str(run.estimated_cost),
                        "stop_reason": run.stop_reason,
                    },
                )

            new_steps = db.scalars(
                select(Step)
                .where(Step.run_id == run_id, Step.step_number > last_step_number)
                .order_by(Step.step_number)
            ).all()
            for step in new_steps:
                last_step_number = step.step_number
                yield _format_sse(
                    "step",
                    StepResponse.model_validate(step).model_dump(mode="json"),
                )

            if run.status in TERMINAL_RUN_STATUSES:
                latest_snapshot_id = db.scalar(
                    select(Snapshot.id)
                    .where(Snapshot.run_id == run.id)
                    .order_by(desc(Snapshot.created_at))
                    .limit(1)
                )
                yield _format_sse(
                    "complete",
                    {
                        "run_id": str(run.id),
                        "status": run.status,
                        "stop_reason": run.stop_reason,
                        "latest_snapshot_id": str(latest_snapshot_id) if latest_snapshot_id else None,
                    },
                )
                break

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval
        else:
            yield _format_sse("timeout", {"run_id": str(run_id), "detail": "Stream timeout reached."})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
