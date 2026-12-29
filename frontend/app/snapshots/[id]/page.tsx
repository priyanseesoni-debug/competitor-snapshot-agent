"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { SourceLinks } from "@/components/SourceLinks";
import { StatusBadge } from "@/components/StatusBadge";
import {
  SnapshotRecord,
  formatCost,
  formatDate,
  getSafeHref,
  getSnapshot,
  rerunResearch,
} from "@/lib/api";

export default function SnapshotDetailsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const snapshotId = params.id;

  const [snapshot, setSnapshot] = useState<SnapshotRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rerunning, setRerunning] = useState(false);

  useEffect(() => {
    getSnapshot(snapshotId)
      .then(setSnapshot)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load snapshot.")
      );
  }, [snapshotId]);

  const sourceIndexMap = useMemo(() => {
    const map = new Map<string, number>();
    (snapshot?.report_data.sources || []).forEach((s, idx) => {
      if (s.url) map.set(s.url, idx + 1);
    });
    return map;
  }, [snapshot]);

  async function handleRerun() {
    if (!snapshot) return;
    setRerunning(true);
    try {
      const newRun = await rerunResearch(snapshot.run_id);
      router.push(`/runs/${newRun.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start re-run.");
      setRerunning(false);
    }
  }

  if (error) {
    return (
      <div className="space-y-4">
        <Link href="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← Back to Dashboard
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      </div>
    );
  }

  if (!snapshot) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading snapshot...</div>;
  }

  const r = snapshot.report_data;
  const m = r.metrics;

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4">
          <Link href="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
            ← Dashboard
          </Link>
          <Link
            href={`/runs/${snapshot.run_id}`}
            className="text-sm text-slate-500 hover:text-slate-900"
          >
            View Run Steps
          </Link>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/compare/${snapshot.id}`}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Compare Competitors
          </Link>
          <Link
            href={`/changes?snapshotId=${snapshot.id}`}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Check Changes
          </Link>
          <button
            type="button"
            onClick={() => window.print()}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Print / PDF
          </button>
          <button
            type="button"
            onClick={handleRerun}
            disabled={rerunning}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {rerunning ? "Starting..." : "Re-run Research"}
          </button>
        </div>
      </div>

      {/* Report Header */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Competitor Intelligence Snapshot
            </p>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">{r.company_identity.name}</h1>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600">
              {r.company_identity.website && (
                <a
                  href={getSafeHref(r.company_identity.website)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-700 hover:underline"
                >
                  {r.company_identity.website}
                </a>
              )}
              {r.company_identity.industry && <span>· {r.company_identity.industry}</span>}
              {r.company_identity.location && <span>· {r.company_identity.location}</span>}
            </div>
          </div>
          <div className="text-right text-xs text-slate-500">
            <div>Generated {formatDate(snapshot.created_at)}</div>
            <div className="mt-0.5 font-mono">stop: {r.stop_reason}</div>
          </div>
        </div>

        {/* Metrics Strip */}
        <div className="mt-5 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 text-xs sm:grid-cols-5">
          <div>
            <div className="text-slate-500">Total Tokens</div>
            <div className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {m.total_tokens.toLocaleString()}
            </div>
            <div className="text-[11px] text-slate-400">
              {m.input_tokens.toLocaleString()} in / {m.output_tokens.toLocaleString()} out
            </div>
          </div>
          <div>
            <div className="text-slate-500">Estimated Cost</div>
            <div className="mt-0.5 font-semibold text-slate-900">{formatCost(m.estimated_cost)}</div>
          </div>
          <div>
            <div className="text-slate-500">Model</div>
            <div className="mt-0.5 font-mono text-slate-900">{m.model_used || "—"}</div>
          </div>
          <div>
            <div className="text-slate-500">Research Calls</div>
            <div className="mt-0.5 text-slate-900">
              {m.searches_used} searches · {m.fetches_used} fetches
            </div>
          </div>
          <div>
            <div className="text-slate-500">Duration</div>
            <div className="mt-0.5 tabular-nums text-slate-900">{m.elapsed_seconds}s</div>
          </div>
        </div>

        {r.research_checkpoints && (
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-[11px]">
            <span className="font-medium text-slate-500">Checkpoints:</span>
            {Object.entries(r.research_checkpoints).map(([stage, stageStatus]) => (
              <span
                key={stage}
                className={`rounded-full border px-2 py-0.5 font-medium ${
                  stageStatus === "completed"
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : stageStatus === "fallback"
                    ? "border-amber-200 bg-amber-50 text-amber-700"
                    : "border-slate-200 bg-slate-50 text-slate-600"
                }`}
              >
                {stage.replace(/_/g, " ")}: {stageStatus}
              </span>
            ))}
          </div>
        )}

        {r.competitor_analysis_usage && (
          <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-800">
                Combined Token Usage (Company + Competitor Analysis)
              </span>
              <span className="font-bold tabular-nums text-slate-900">
                {r.competitor_analysis_usage.combined_total_tokens.toLocaleString()} total tokens
              </span>
            </div>
            <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-600">
              <span className="rounded border border-slate-200 bg-white px-2 py-0.5">
                Primary ({r.company_identity.name}):{" "}
                <strong className="tabular-nums">
                  {r.competitor_analysis_usage.primary_total_tokens.toLocaleString()}
                </strong>
              </span>
              {r.competitor_analysis_usage.competitors.map((c) => (
                <Link
                  key={c.run_id}
                  href={`/snapshots/${c.snapshot_id}`}
                  className="rounded border border-slate-200 bg-white px-2 py-0.5 hover:border-blue-300 hover:text-blue-700"
                >
                  {c.name}: <strong className="tabular-nums">{c.total_tokens.toLocaleString()}</strong>
                </Link>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Security Notice if Prompt Injection Was Detected */}
      {r.injection_warnings && r.injection_warnings.length > 0 && (
        <section className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <div className="font-semibold">Untrusted Content Notice</div>
          <p className="mt-1 text-xs text-amber-800">
            Suspicious instruction-like text was detected on {r.injection_warnings.length} source(s)
            and treated strictly as untrusted data (ignored as instructions).
          </p>
        </section>
      )}

      {/* Conflicting Sources */}
      {r.conflicts && r.conflicts.length > 0 && (
        <section className="rounded-xl border border-red-200 bg-red-50/60 p-6">
          <div className="flex items-center gap-2">
            <h2 className="text-base font-semibold text-red-900">Conflicting Information</h2>
            <StatusBadge status="Conflicting" />
          </div>
          <ul className="mt-3 space-y-2 text-sm text-red-900">
            {r.conflicts.map((conflict, idx) => (
              <li key={idx} className="rounded-lg border border-red-200 bg-white p-3">
                <span className="font-semibold">{conflict.topic}:</span> {conflict.description}
                <SourceLinks urls={conflict.source_urls} sourceIndexMap={sourceIndexMap} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Company Overview */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">Company Overview</h2>
          <StatusBadge status={r.company_overview.status} />
        </div>
        <p className="mt-3 text-sm leading-relaxed text-slate-700">{r.company_overview.summary}</p>
        {r.company_overview.claims.length > 0 && (
          <ul className="mt-3 space-y-2 text-sm text-slate-700">
            {r.company_overview.claims.map((c, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
                <div>
                  {c.statement}
                  <SourceLinks urls={c.source_urls} sourceIndexMap={sourceIndexMap} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Two-column grid: Offer & Pricing */}
      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">Products & Services</h2>
            <StatusBadge status={r.products_services.status} />
          </div>
          {r.products_services.summary && (
            <p className="mt-3 text-sm text-slate-700">{r.products_services.summary}</p>
          )}
          {r.products_services.items.length > 0 && (
            <ul className="mt-3 space-y-3 text-sm">
              {r.products_services.items.map((item, idx) => (
                <li key={idx} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <div className="font-medium text-slate-900">
                    {item.name}
                    <SourceLinks urls={item.source_urls} sourceIndexMap={sourceIndexMap} />
                  </div>
                  {item.description && (
                    <p className="mt-1 text-xs text-slate-600">{item.description}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">Public Pricing</h2>
            <StatusBadge status={r.pricing.status} />
          </div>
          <p className="mt-3 text-sm text-slate-700">{r.pricing.summary}</p>
          {r.pricing.claims.length > 0 && (
            <ul className="mt-3 space-y-2 text-sm text-slate-700">
              {r.pricing.claims.map((c, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
                  <div>
                    {c.statement}
                    <SourceLinks urls={c.source_urls} sourceIndexMap={sourceIndexMap} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Target Audience */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">Target Audience</h2>
          <StatusBadge status={r.target_audience.status} />
        </div>
        {r.target_audience.summary && (
          <p className="mt-3 text-sm text-slate-700">{r.target_audience.summary}</p>
        )}
        {r.target_audience.claims.length > 0 && (
          <ul className="mt-3 space-y-2 text-sm text-slate-700">
            {r.target_audience.claims.map((c, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
                <div>
                  {c.statement}
                  <SourceLinks urls={c.source_urls} sourceIndexMap={sourceIndexMap} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Competitors (up to 3) */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">Relevant Competitors</h2>
          <StatusBadge status={r.competitors.status} />
        </div>
        {r.competitors.summary && (
          <p className="mt-2 text-sm text-slate-600">{r.competitors.summary}</p>
        )}
        {r.competitors.items.length > 0 && (
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            {r.competitors.items.map((comp, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="font-semibold text-slate-900">{comp.name}</div>
                {comp.website && (
                  <a
                    href={getSafeHref(comp.website)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-700 hover:underline"
                  >
                    {comp.website}
                  </a>
                )}
                <p className="mt-2 text-xs text-slate-700">{comp.reason}</p>
                <div className="mt-2">
                  <SourceLinks urls={comp.source_urls} sourceIndexMap={sourceIndexMap} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Recent News */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">Recent News & Announcements</h2>
          <StatusBadge status={r.recent_news.status} />
        </div>
        {r.recent_news.summary && (
          <p className="mt-2 text-sm text-slate-600">{r.recent_news.summary}</p>
        )}
        {r.recent_news.items.length > 0 && (
          <ul className="mt-3 space-y-3 text-sm">
            {r.recent_news.items.map((item, idx) => (
              <li key={idx} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="font-medium text-slate-900">{item.title}</span>
                  {item.date && <span className="text-xs text-slate-500">{item.date}</span>}
                </div>
                <p className="mt-1 text-xs text-slate-700">
                  {item.summary}
                  <SourceLinks urls={item.source_urls} sourceIndexMap={sourceIndexMap} />
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Research Gaps & Limitations */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">
          Missing Information & Research Limitations
        </h2>
        {r.research_gaps.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No major research gaps recorded.</p>
        ) : (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {r.research_gaps.map((gap, idx) => (
              <li key={idx}>{gap}</li>
            ))}
          </ul>
        )}
      </section>

      {/* Sources Checked */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">
          Sources Checked ({r.sources.length})
        </h2>
        {r.sources.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No sources recorded.</p>
        ) : (
          <ol className="mt-3 space-y-2 text-sm">
            {r.sources.map((src, idx) => (
              <li key={src.url} className="flex items-start gap-2">
                <span className="w-6 shrink-0 text-xs font-medium text-slate-400">
                  [{idx + 1}]
                </span>
                <div className="min-w-0">
                  <a
                    href={getSafeHref(src.url)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="break-all font-medium text-blue-700 hover:underline"
                  >
                    {src.title || src.url}
                  </a>
                  <div className="break-all text-xs text-slate-500">
                    {src.url}
                    {src.fetched ? " · full page fetched" : " · search snippet"}
                    {src.published_date ? ` · ${src.published_date}` : ""}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
