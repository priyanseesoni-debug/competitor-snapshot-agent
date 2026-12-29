"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  API_BASE_URL,
  AgentStep,
  CompanyCandidate,
  ResearchRun,
  formatCost,
  getRun,
  getRunSteps,
  getSafeHref,
  selectCompany,
} from "@/lib/api";

const TOKEN_BUDGET = 75000;
const SYNTHESIS_RESERVE = 8000;
const TERMINAL_STATUSES = new Set([
  "completed",
  "completed_with_limits",
  "failed",
  "insufficient_info",
  "awaiting_disambiguation",
]);

function formatCompactJson(data: Record<string, unknown> | null): string {
  if (!data) return "—";
  try {
    const str = JSON.stringify(data, null, 2);
    return str.length > 600 ? str.slice(0, 600) + "\n..." : str;
  } catch {
    return String(data);
  }
}

export default function LiveResearchPage() {
  const params = useParams<{ id: string }>();
  const runId = params.id;

  const [run, setRun] = useState<ResearchRun | null>(null);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sseConnected, setSseConnected] = useState(false);
  const [streamVersion, setStreamVersion] = useState(0);

  const [selecting, setSelecting] = useState<string | null>(null);
  const [manualWebsite, setManualWebsite] = useState("");

  const loadSnapshotData = useCallback(async () => {
    try {
      const [runData, stepsData] = await Promise.all([getRun(runId), getRunSteps(runId)]);
      setRun(runData);
      setSteps(stepsData);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load research run.");
    }
  }, [runId]);

  useEffect(() => {
    loadSnapshotData();
  }, [loadSnapshotData, streamVersion]);

  useEffect(() => {
    const source = new EventSource(`${API_BASE_URL}/api/runs/${runId}/stream`);

    source.onopen = () => setSseConnected(true);

    source.addEventListener("status", (event) => {
      try {
        const data = JSON.parse((event as MessageEvent).data);
        setRun((prev) =>
          prev
            ? {
                ...prev,
                status: data.status ?? prev.status,
                total_tokens: data.total_tokens ?? prev.total_tokens,
                input_tokens: data.input_tokens ?? prev.input_tokens,
                output_tokens: data.output_tokens ?? prev.output_tokens,
                estimated_cost: data.estimated_cost ?? prev.estimated_cost,
                stop_reason: data.stop_reason ?? prev.stop_reason,
              }
            : prev
        );
      } catch {
        // ignore malformed chunk
      }
    });

    source.addEventListener("step", (event) => {
      try {
        const newStep = JSON.parse((event as MessageEvent).data) as AgentStep;
        setSteps((prev) => {
          if (prev.some((s) => s.step_number === newStep.step_number)) return prev;
          return [...prev, newStep].sort((a, b) => a.step_number - b.step_number);
        });
      } catch {
        // ignore malformed chunk
      }
    });

    source.addEventListener("complete", (event) => {
      try {
        const data = JSON.parse((event as MessageEvent).data);
        setRun((prev) =>
          prev
            ? {
                ...prev,
                status: data.status ?? prev.status,
                stop_reason: data.stop_reason ?? prev.stop_reason,
                latest_snapshot_id: data.latest_snapshot_id ?? prev.latest_snapshot_id,
              }
            : prev
        );
      } catch {
        // ignore
      }
      setSseConnected(false);
      source.close();
      // Pull final DB record (including disambiguation_candidates if needed)
      loadSnapshotData();
    });

    source.onerror = () => {
      setSseConnected(false);
      source.close();
    };

    return () => {
      source.close();
      setSseConnected(false);
    };
  }, [runId, streamVersion, loadSnapshotData]);

  async function handleSelectCandidate(candidate: CompanyCandidate) {
    setSelecting(candidate.domain);
    setError(null);
    try {
      const updated = await selectCompany(runId, candidate.name, candidate.website);
      setRun(updated);
      setStreamVersion((v) => v + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not select company.");
    } finally {
      setSelecting(null);
    }
  }

  async function handleManualWebsiteSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!run || !manualWebsite.trim()) return;
    setSelecting("manual");
    setError(null);
    try {
      const updated = await selectCompany(runId, run.company_name, manualWebsite.trim());
      setRun(updated);
      setManualWebsite("");
      setStreamVersion((v) => v + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid website URL.");
    } finally {
      setSelecting(null);
    }
  }

  const tokenPercent = Math.min(100, Math.round(((run?.total_tokens ?? 0) / TOKEN_BUDGET) * 100));
  const isTerminal = run ? TERMINAL_STATUSES.has(run.status) : false;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link href="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← Back to Dashboard
        </Link>
        {sseConnected && !isTerminal && (
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700">
            <span className="h-2 w-2 rounded-full bg-blue-600" />
            Live SSE connected
          </span>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Summary Header */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-semibold text-slate-900">
                {run?.company_name || "Loading..."}
              </h1>
              {run && <StatusBadge status={run.status} />}
            </div>
            {run?.website && (
              <a
                href={getSafeHref(run.website)}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 inline-block text-sm text-blue-700 hover:underline"
              >
                {run.website}
              </a>
            )}
            {run?.stop_reason && (
              <p className="mt-1 text-xs text-slate-500">
                Stop reason: <span className="font-mono">{run.stop_reason}</span>
              </p>
            )}
          </div>

          {run?.latest_snapshot_id && (
            <Link
              href={`/snapshots/${run.latest_snapshot_id}`}
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Open Snapshot Report →
            </Link>
          )}
        </div>

        {/* Token Usage Meter */}
        <div className="mt-5 grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-4">
          <div className="sm:col-span-2">
            <div className="mb-1 flex justify-between text-xs text-slate-600">
              <span>Token Budget Usage</span>
              <span className="font-medium tabular-nums">
                {(run?.total_tokens ?? 0).toLocaleString()} / {TOKEN_BUDGET.toLocaleString()} (
                {tokenPercent}%)
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full ${
                  tokenPercent >= 90 ? "bg-amber-500" : "bg-slate-900"
                }`}
                style={{ width: `${tokenPercent}%` }}
              />
            </div>
            <div className="mt-1 text-[11px] text-slate-500">
              Input: {(run?.input_tokens ?? 0).toLocaleString()} · Output:{" "}
              {(run?.output_tokens ?? 0).toLocaleString()} · {SYNTHESIS_RESERVE.toLocaleString()}{" "}
              reserved for snapshot synthesis
            </div>
          </div>

          <div>
            <div className="text-xs text-slate-500">Model</div>
            <div className="mt-0.5 font-mono text-sm text-slate-900">
              {run?.model_used || "pending"}
            </div>
          </div>

          <div>
            <div className="text-xs text-slate-500">Estimated Cost</div>
            <div className="mt-0.5 text-sm font-medium text-slate-900">
              {formatCost(run?.estimated_cost)}
            </div>
          </div>
        </div>
      </section>

      {/* Disambiguation Selection Screen */}
      {run?.status === "awaiting_disambiguation" && (
        <section className="rounded-xl border border-purple-200 bg-purple-50/40 p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">
            Multiple matching companies found
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Select the exact business you want to research so the agent does not analyze the wrong
            company.
          </p>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {(run.disambiguation_candidates || []).map((candidate) => (
              <div
                key={candidate.domain}
                className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4"
              >
                <div>
                  <div className="font-semibold text-slate-900">{candidate.name}</div>
                  <div className="text-xs text-blue-700">{candidate.domain}</div>
                  {(candidate.industry || candidate.location) && (
                    <div className="mt-1 text-xs text-slate-500">
                      {[candidate.industry, candidate.location].filter(Boolean).join(" · ")}
                    </div>
                  )}
                  {candidate.description && (
                    <p className="mt-2 text-xs text-slate-600">{candidate.description}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => handleSelectCandidate(candidate)}
                  disabled={selecting !== null}
                  className="mt-4 w-full rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {selecting === candidate.domain ? "Starting..." : "Select & Research"}
                </button>
              </div>
            ))}
          </div>

          <form onSubmit={handleManualWebsiteSubmit} className="mt-5 flex flex-wrap gap-2 border-t border-purple-200 pt-4">
            <input
              type="text"
              value={manualWebsite}
              onChange={(e) => setManualWebsite(e.target.value)}
              placeholder="Or enter the exact website URL (e.g. mercury.com)"
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
            />
            <button
              type="submit"
              disabled={selecting !== null || !manualWebsite.trim()}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              Use This Website
            </button>
          </form>
        </section>
      )}

      {/* Live Step Log */}
      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 px-6 py-4">
          <h2 className="text-base font-semibold text-slate-900">Agent Step Log</h2>
          <p className="text-xs text-slate-500">
            Every tool decision, safety check, and token count recorded live from the manual agent
            loop.
          </p>
        </div>

        {steps.length === 0 ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">
            {isTerminal
              ? "No steps were recorded for this run."
              : "Waiting for agent to execute Step 1..."}
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {steps.map((step) => (
              <div key={step.id || step.step_number} className="px-6 py-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-700">
                      {step.step_number}
                    </span>
                    <span className="font-mono text-sm font-semibold text-slate-900">
                      {step.tool_name}
                    </span>
                    <StatusBadge status={step.status} />
                  </div>
                  <div className="text-xs tabular-nums text-slate-500">
                    {step.tokens.toLocaleString()} tokens
                  </div>
                </div>

                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg bg-slate-50 p-3">
                    <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-slate-400">
                      Input
                    </div>
                    <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-xs text-slate-700">
                      {formatCompactJson(step.input)}
                    </pre>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3">
                    <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-slate-400">
                      Output
                    </div>
                    <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-xs text-slate-700">
                      {formatCompactJson(step.output)}
                    </pre>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
