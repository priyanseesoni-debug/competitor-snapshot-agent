"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Fragment, useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ResearchRun,
  createRun,
  formatCost,
  formatDate,
  listRuns,
  rerunResearch,
} from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [companyName, setCompanyName] = useState("");
  const [website, setWebsite] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [runsError, setRunsError] = useState<string | null>(null);
  const [rerunningId, setRerunningId] = useState<string | null>(null);
  const [expandedRuns, setExpandedRuns] = useState<Set<string>>(new Set());

  function toggleExpanded(runId: string) {
    setExpandedRuns((prev) => {
      const next = new Set(prev);
      if (next.has(runId)) next.delete(runId);
      else next.add(runId);
      return next;
    });
  }

  async function refreshRuns() {
    try {
      setRunsError(null);
      const data = await listRuns();
      setRuns(data);
    } catch (err) {
      setRunsError(err instanceof Error ? err.message : "Could not load research runs.");
    } finally {
      setLoadingRuns(false);
    }
  }

  useEffect(() => {
    refreshRuns();
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!companyName.trim()) {
      setFormError("Please enter a company name.");
      return;
    }
    setFormError(null);
    setSubmitting(true);
    try {
      const created = await createRun(companyName, website);
      router.push(`/runs/${created.id}`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to start research.");
      setSubmitting(false);
    }
  }

  async function handleRerun(runId: string) {
    setRerunningId(runId);
    try {
      const newRun = await rerunResearch(runId);
      router.push(`/runs/${newRun.id}`);
    } catch (err) {
      setRunsError(err instanceof Error ? err.message : "Failed to re-run research.");
      setRerunningId(null);
    }
  }

  return (
    <div className="space-y-8">
      {/* Start Research Card */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-5">
          <h1 className="text-xl font-semibold text-slate-900">Start Competitor Research</h1>
          <p className="mt-1 text-sm text-slate-600">
            Enter a company name (and optional website) to generate a source-backed one-page
            snapshot. Ambiguous names will prompt you to pick the right business first.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-12">
          <div className="sm:col-span-5">
            <label htmlFor="companyName" className="mb-1 block text-sm font-medium text-slate-700">
              Company name <span className="text-red-500">*</span>
            </label>
            <input
              id="companyName"
              type="text"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="e.g. Linear, Stripe, or Mercury"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
              disabled={submitting}
            />
          </div>

          <div className="sm:col-span-4">
            <label htmlFor="website" className="mb-1 block text-sm font-medium text-slate-700">
              Website <span className="text-xs font-normal text-slate-400">(optional)</span>
            </label>
            <input
              id="website"
              type="text"
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
              placeholder="e.g. linear.app"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
              disabled={submitting}
            />
          </div>

          <div className="flex items-end sm:col-span-3">
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? "Starting..." : "Start Research"}
            </button>
          </div>
        </form>

        {formError && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {formError}
          </div>
        )}
      </section>

      {/* Previous Research Runs */}
      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Previous Research Runs</h2>
            <p className="text-xs text-slate-500">
              Each re-run creates a new record and preserves previous snapshots.
            </p>
          </div>
          <button
            type="button"
            onClick={refreshRuns}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>

        {runsError && (
          <div className="m-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {runsError}
          </div>
        )}

        {loadingRuns ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">Loading runs...</div>
        ) : runs.length === 0 ? (
          <div className="px-6 py-12 text-center text-sm text-slate-500">
            No research runs yet. Enter a company above to create your first snapshot.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-6 py-3">Company</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Tokens</th>
                  <th className="px-4 py-3">Est. Cost</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.map((run) => {
                  const children = run.competitor_runs || [];
                  const hasChildren = children.length > 0;
                  const isExpanded = expandedRuns.has(run.id);
                  const combinedTokens = run.combined_total_tokens ?? run.total_tokens;
                  const compTokens = run.competitor_tokens ?? 0;

                  return (
                    <Fragment key={run.id}>
                      <tr className="hover:bg-slate-50">
                        <td className="px-6 py-3">
                          <div className="font-medium text-slate-900">{run.company_name}</div>
                          {run.website && (
                            <div className="text-xs text-slate-500">{run.website}</div>
                          )}
                          {hasChildren && (
                            <button
                              type="button"
                              onClick={() => toggleExpanded(run.id)}
                              className="mt-1 inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-200"
                            >
                              {isExpanded ? "▾" : "▸"} {children.length} competitor
                              {children.length > 1 ? "s" : ""} analyzed (
                              {compTokens.toLocaleString()} tokens)
                            </button>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={run.status} />
                          {run.stop_reason === "llm_error" && (
                            <div className="mt-0.5 text-[10px] text-orange-700">
                              Gemini transient error
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 tabular-nums text-slate-700">
                          <div className="font-medium">{combinedTokens.toLocaleString()}</div>
                          {compTokens > 0 && (
                            <div className="text-[10px] text-slate-500">
                              {run.total_tokens.toLocaleString()} main + {compTokens.toLocaleString()} comp
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          {formatCost(run.estimated_cost)}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {formatDate(run.created_at)}
                        </td>
                        <td className="px-6 py-3 text-right">
                          <div className="inline-flex items-center gap-2">
                            <Link
                              href={`/runs/${run.id}`}
                              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                            >
                              {run.status === "awaiting_disambiguation"
                                ? "Select Company"
                                : "Live Log"}
                            </Link>
                            {run.latest_snapshot_id && (
                              <Link
                                href={`/snapshots/${run.latest_snapshot_id}`}
                                className="rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                              >
                                Snapshot
                              </Link>
                            )}
                            <button
                              type="button"
                              onClick={() => handleRerun(run.id)}
                              disabled={rerunningId === run.id}
                              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                            >
                              {rerunningId === run.id ? "..." : "Re-run"}
                            </button>
                          </div>
                        </td>
                      </tr>

                      {hasChildren &&
                        isExpanded &&
                        children.map((child) => (
                          <tr key={child.id} className="bg-slate-50/70">
                            <td className="py-2.5 pl-12 pr-6">
                              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-800">
                                <span className="text-slate-400">↳</span>
                                <span>{child.company_name}</span>
                                <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] font-normal text-slate-600">
                                  competitor
                                </span>
                              </div>
                              {child.website && (
                                <div className="pl-4 text-[11px] text-slate-500">
                                  {child.website}
                                </div>
                              )}
                            </td>
                            <td className="px-4 py-2.5">
                              <StatusBadge status={child.status} />
                            </td>
                            <td className="px-4 py-2.5 text-xs tabular-nums text-slate-600">
                              {child.total_tokens.toLocaleString()}
                            </td>
                            <td className="px-4 py-2.5 text-xs text-slate-500">
                              {formatCost(child.estimated_cost)}
                            </td>
                            <td className="px-4 py-2.5 text-[11px] text-slate-500">
                              {formatDate(child.created_at)}
                            </td>
                            <td className="px-6 py-2.5 text-right">
                              <div className="inline-flex items-center gap-2">
                                <Link
                                  href={`/runs/${child.id}`}
                                  className="rounded-md border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                                >
                                  Live Log
                                </Link>
                                {child.latest_snapshot_id && (
                                  <Link
                                    href={`/snapshots/${child.latest_snapshot_id}`}
                                    className="rounded-md bg-slate-700 px-2 py-0.5 text-[11px] font-medium text-white hover:bg-slate-800"
                                  >
                                    Snapshot
                                  </Link>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
