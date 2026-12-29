"""FastAPI background execution runner persisting live agent progress to PostgreSQL."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.core.database import get_session_factory
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.models.step import Step
from app.services.agent import RecordedStep, _AgentState, run_research_agent


def execute_research_run(run_id: uuid.UUID) -> None:
    """Run the research agent for `run_id`, persisting every step immediately for SSE."""
    session_factory = get_session_factory()
    with session_factory() as db:
        run = db.get(Run, run_id)
        if run is None:
            return

        run.status = "running"
        db.commit()

        company_name = run.company_name
        website = run.website

        def _persist_step(recorded: RecordedStep, state: _AgentState) -> None:
            step_row = Step(
                run_id=run_id,
                step_number=recorded.step_number,
                tool_name=recorded.tool_name,
                input=recorded.input_data,
                output=recorded.output_data,
                tokens=recorded.tokens,
                status=recorded.status,
            )
            db.add(step_row)
            run.input_tokens = state.input_tokens
            run.output_tokens = state.output_tokens
            run.total_tokens = state.total_tokens
            run.model_used = state.model_used or run.model_used
            run.estimated_cost = state.estimated_cost
            db.commit()

        try:
            result = run_research_agent(
                company_name=company_name,
                website=website,
                on_step=_persist_step,
            )
        except Exception as exc:
            run.status = "failed"
            run.stop_reason = f"unhandled_error:{type(exc).__name__}"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return

        run.status = result.status
        run.stop_reason = result.stop_reason
        run.input_tokens = result.input_tokens
        run.output_tokens = result.output_tokens
        run.total_tokens = result.total_tokens
        run.model_used = result.model_used
        run.estimated_cost = result.estimated_cost
        run.completed_at = datetime.now(timezone.utc)

        # Persist an initial evidence snapshot (upgraded with full structured synthesis in Phase 5)
        snapshot = Snapshot(
            run_id=run_id,
            report_data={
                "company_name": result.company_name,
                "website": result.website,
                "summary": result.summary or "No summary generated.",
                "missing_info": result.missing_info,
                "sources": result.sources,
                "injection_warnings": result.injection_warnings,
                "stop_reason": result.stop_reason,
                "metrics": {
                    "searches_used": result.searches_used,
                    "fetches_used": result.fetches_used,
                    "llm_calls_used": result.llm_calls_used,
                    "elapsed_seconds": result.elapsed_seconds,
                    "input_tokens": result.input_tokens,
                    "output_tokens": result.output_tokens,
                    "total_tokens": result.total_tokens,
                    "model_used": result.model_used,
                    "estimated_cost": str(result.estimated_cost),
                },
            },
        )
        db.add(snapshot)
        db.commit()
