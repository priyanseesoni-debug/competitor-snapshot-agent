"""FastAPI background execution runner persisting live agent progress to PostgreSQL.

Full flow:
1. Identify & disambiguate the target company (`identify_company`).
   - Multiple credible matches -> pause with status `awaiting_disambiguation`.
   - Zero credible matches     -> finish with status `insufficient_info`.
2. Execute the manual bounded research loop (`run_research_agent`), writing each
   step row immediately so the SSE stream updates live.
3. Synthesize and citation-verify the one-page snapshot (`synthesize_snapshot`).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.core.config import settings
from app.core.database import get_session_factory
from app.models.run import Run
from app.models.snapshot import Snapshot
from app.models.step import Step
from app.services.agent import AgentLimits, RecordedStep, _AgentState, run_research_agent
from app.services.identify import identify_company
from app.services.snapshot import NO_PRICING_MESSAGE, synthesize_snapshot


def execute_research_run(run_id: uuid.UUID, *, skip_disambiguation: bool = False) -> None:
    """Run identification, agent loop, and snapshot synthesis for `run_id`."""
    session_factory = get_session_factory()
    with session_factory() as db:
        run = db.get(Run, run_id)
        if run is None:
            return

        run.status = "running"
        db.commit()

        company_name = run.company_name
        website = run.website
        current_max_step = db.scalar(
            select(func.coalesce(func.max(Step.step_number), 0)).where(Step.run_id == run_id)
        ) or 0
        next_step = int(current_max_step) + 1

        try:
            prior_input = run.input_tokens or 0
            prior_output = run.output_tokens or 0
            prior_total = run.total_tokens or 0
            prior_cost = run.estimated_cost or Decimal("0.000000")

            # Step 1: Company identification & disambiguation
            if not skip_disambiguation:
                ident = identify_company(company_name=company_name, website=website)
                prior_input += ident.input_tokens
                prior_output += ident.output_tokens
                prior_total += ident.total_tokens
                prior_cost += ident.estimated_cost

                ident_step = Step(
                    run_id=run_id,
                    step_number=next_step,
                    tool_name="identify_company",
                    input={"company_name": company_name, "website": website},
                    output={
                        "outcome": ident.outcome,
                        "notes": ident.notes,
                        "candidates": [c.to_dict() for c in ident.candidates],
                        "sources_checked_count": len(ident.sources_checked),
                    },
                    tokens=ident.total_tokens,
                    status="completed" if ident.outcome != "no_match" else "failed",
                )
                db.add(ident_step)
                next_step += 1

                run.input_tokens = prior_input
                run.output_tokens = prior_output
                run.total_tokens = prior_total
                run.estimated_cost = prior_cost
                if ident.model_used:
                    run.model_used = ident.model_used

                if ident.outcome == "awaiting_disambiguation":
                    run.status = "awaiting_disambiguation"
                    run.stop_reason = "ambiguous_company_name"
                    db.commit()
                    return

                if ident.outcome == "no_match":
                    run.status = "insufficient_info"
                    run.stop_reason = "no_credible_company_match"
                    run.completed_at = datetime.now(timezone.utc)
                    db.add(
                        Snapshot(
                            run_id=run_id,
                            report_data={
                                "company_identity": {
                                    "name": company_name,
                                    "website": website,
                                    "domain": None,
                                    "industry": None,
                                    "location": None,
                                },
                                "company_overview": {
                                    "status": "Not found",
                                    "summary": ident.notes or "No credible matching company was found.",
                                    "claims": [],
                                },
                                "products_services": {"status": "Not checked", "summary": "", "items": []},
                                "pricing": {"status": "Not checked", "summary": NO_PRICING_MESSAGE, "claims": []},
                                "target_audience": {"status": "Not checked", "summary": "", "claims": []},
                                "competitors": {"status": "Not checked", "summary": "", "items": []},
                                "recent_news": {"status": "Not checked", "summary": "", "items": []},
                                "conflicts": [],
                                "research_gaps": [
                                    ident.notes or "No credible company match found.",
                                    "Please supply an official company website URL or more details and re-run.",
                                ],
                                "sources": ident.sources_checked,
                                "injection_warnings": [],
                                "stop_reason": "no_credible_company_match",
                                "metrics": {
                                    "searches_used": 1,
                                    "fetches_used": 0,
                                    "llm_calls_used": 1 if ident.total_tokens else 0,
                                    "elapsed_seconds": 0.0,
                                    "input_tokens": prior_input,
                                    "output_tokens": prior_output,
                                    "total_tokens": prior_total,
                                    "model_used": run.model_used or "",
                                    "estimated_cost": str(prior_cost),
                                },
                            },
                        )
                    )
                    db.commit()
                    return

                # Single credible match found — lock onto its verified identity
                if ident.selected is not None:
                    company_name = ident.selected.name
                    website = ident.selected.website
                    run.company_name = company_name
                    run.website = website

                db.commit()

            # Step 2..N: Manual bounded agent loop
            # Reserve tokens specifically for final synthesis so every report section
            # completes cleanly instead of starving the synthesis step.
            step_offset = next_step - 1
            loop_limits = AgentLimits.from_settings()
            reserved_for_synthesis = min(
                settings.synthesis_reserved_tokens,
                max(0, loop_limits.max_cumulative_tokens // 3),
            )
            loop_limits.max_cumulative_tokens = max(
                2000, loop_limits.max_cumulative_tokens - reserved_for_synthesis
            )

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
                run.input_tokens = prior_input + state.input_tokens
                run.output_tokens = prior_output + state.output_tokens
                run.total_tokens = prior_total + state.total_tokens
                run.model_used = state.model_used or run.model_used
                run.estimated_cost = prior_cost + state.estimated_cost
                db.commit()

            result = run_research_agent(
                company_name=company_name,
                website=website,
                limits=loop_limits,
                on_step=_persist_step,
                step_offset=step_offset,
                initial_tokens=prior_total,
            )

            # Final step: Structured citation-verified snapshot synthesis
            remaining_tokens = max(0, settings.max_cumulative_tokens - (prior_total + result.total_tokens))
            # Pass combined totals into result for accurate snapshot metrics
            result.input_tokens += prior_input
            result.output_tokens += prior_output
            result.total_tokens += prior_total
            result.estimated_cost += prior_cost

            report_data, syn_in, syn_out, syn_tot, syn_cost = synthesize_snapshot(
                result,
                max_remaining_tokens=remaining_tokens,
            )

            synthesis_completed = not any(
                "Skipped final LLM synthesis" in g or "Final synthesis failed" in g
                for g in report_data.get("research_gaps", [])
            )
            report_data["research_checkpoints"] = {
                "identify_company": "completed" if not skip_disambiguation else "skipped",
                "web_search": "completed" if result.searches_used > 0 else "not_run",
                "webpage_fetch": "completed" if result.fetches_used > 0 else "skipped",
                "synthesize_snapshot": "completed" if synthesis_completed else "fallback",
            }

            final_step_number = step_offset + len(result.steps) + 1
            db.add(
                Step(
                    run_id=run_id,
                    step_number=final_step_number,
                    tool_name="synthesize_snapshot",
                    input={"sources_count": len(result.sources), "reserved_tokens": reserved_for_synthesis},
                    output={
                        "overview_status": report_data["company_overview"]["status"],
                        "pricing_status": report_data["pricing"]["status"],
                        "competitors_found": len(report_data["competitors"]["items"]),
                        "research_gaps_count": len(report_data["research_gaps"]),
                        "synthesis_mode": "llm" if synthesis_completed else "fallback",
                    },
                    tokens=syn_tot,
                    status="completed" if synthesis_completed else "limit_reached",
                )
            )

            run.status = result.status
            run.stop_reason = result.stop_reason
            run.input_tokens = result.input_tokens
            run.output_tokens = result.output_tokens
            run.total_tokens = result.total_tokens
            run.model_used = result.model_used or run.model_used
            run.estimated_cost = result.estimated_cost
            run.completed_at = datetime.now(timezone.utc)

            # Ensure metrics inside report_data match persisted run row exactly
            report_data["metrics"]["input_tokens"] = run.input_tokens
            report_data["metrics"]["output_tokens"] = run.output_tokens
            report_data["metrics"]["total_tokens"] = run.total_tokens
            report_data["metrics"]["estimated_cost"] = str(run.estimated_cost)

            db.add(Snapshot(run_id=run_id, report_data=report_data))
            db.commit()

        except Exception as exc:
            run.status = "failed"
            run.stop_reason = f"unhandled_error:{type(exc).__name__}"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
