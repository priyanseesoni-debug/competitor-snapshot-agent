"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  ChangeReport,
  MonitoredCompany,
  createMonitoredCompany,
  formatDate,
  getSafeHref,
  getSnapshotChanges,
  listMonitoredCompanies,
  toggleMonitoredCompany,
  triggerMonitoredRun,
} from "@/lib/api";

function ChangesContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const snapshotId = searchParams.get("snapshotId");

  const [companies, setCompanies] = useState<MonitoredCompany[]>([]);
  const [name, setName] = useState("");
  const [website, setWebsite] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [changeReport, setChangeReport] = useState<ChangeReport | null>(null);

  async function refresh() {
    try {
      setCompanies(await listMonitoredCompanies());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load monitored companies.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    if (!snapshotId) return;
    getSnapshotChanges(snapshotId)
      .then(setChangeReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load changes."));
  }, [snapshotId]);

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setError(null);
    try {
      await createMonitoredCompany(name, website);
      setName("");
      setWebsite("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add monitored company.");
    }
  }

  async function handleToggle(c: MonitoredCompany) {
    try {
      await toggleMonitoredCompany(c.id, !c.monitoring_enabled);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update monitoring status.");
    }
  }

  async function handleTrigger(c: MonitoredCompany) {
    try {
      const run = await triggerMonitoredRun(c.id);
      router.push(`/runs/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to trigger run.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Monthly Monitoring & Change Report</h1>
          <p className="mt-1 text-sm text-slate-600">
            Powered by GitHub Actions scheduled monthly workflows (free tier, no paid scheduler).
          </p>
        </div>
        <Link href="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← Dashboard
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Snapshot Change Detection Report */}
      {changeReport && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Snapshot Change Report</h2>
          {!changeReport.has_previous ? (
            <p className="mt-2 text-sm text-slate-600">{changeReport.message}</p>
          ) : changeReport.no_meaningful_changes ? (
            <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              No meaningful changes detected between {formatDate(changeReport.old_created_at)} and{" "}
              {formatDate(changeReport.new_created_at)}.
            </div>
          ) : (
            <div className="mt-4 space-y-4 text-sm">
              {(changeReport.pricing_changes || []).length > 0 && (
                <div>
                  <h3 className="font-semibold text-red-800">Public Pricing Changes</h3>
                  <ul className="mt-2 space-y-2">
                    {changeReport.pricing_changes!.map((p, i) => (
                      <li key={i} className="rounded-lg border border-red-200 bg-red-50/50 p-3 text-xs">
                        <div>
                          <span className="font-medium">Before:</span> {p.previous}
                        </div>
                        <div className="mt-1">
                          <span className="font-medium">Now:</span> {p.current}
                        </div>
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {p.current_source_urls.map((u) => (
                            <a
                              key={u}
                              href={getSafeHref(u)}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-blue-700 underline"
                            >
                              {u}
                            </a>
                          ))}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(changeReport.new_services || []).length > 0 && (
                <div>
                  <h3 className="font-semibold text-slate-900">New Products / Services</h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-slate-700">
                    {changeReport.new_services!.map((s, i) => (
                      <li key={i} className="rounded border border-slate-200 bg-slate-50 p-2.5">
                        <span className="font-medium">{s.name}:</span> {s.description}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(changeReport.new_announcements || []).length > 0 && (
                <div>
                  <h3 className="font-semibold text-slate-900">New Announcements</h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-slate-700">
                    {changeReport.new_announcements!.map((n, i) => (
                      <li key={i} className="rounded border border-slate-200 bg-slate-50 p-2.5">
                        <span className="font-medium">{n.title}</span>{" "}
                        {n.date && <span className="text-slate-500">({n.date})</span>} — {n.summary}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(changeReport.newly_discovered || []).length > 0 && (
                <div>
                  <h3 className="font-semibold text-blue-900">
                    Newly Discovered Information (first time found)
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-blue-900">
                    {changeReport.newly_discovered!.map((d, i) => (
                      <li key={i} className="rounded border border-blue-200 bg-blue-50/50 p-2.5">
                        <span className="font-medium">{d.section}:</span> {d.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(changeReport.removed_or_unavailable || []).length > 0 && (
                <div>
                  <h3 className="font-semibold text-amber-900">Removed or Unavailable</h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-amber-900">
                    {changeReport.removed_or_unavailable!.map((r, i) => (
                      <li key={i} className="rounded border border-amber-200 bg-amber-50 p-2.5">
                        <span className="font-medium">{r.section}</span> (previously:{" "}
                        {r.previous_summary})
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* Add Monitored Company */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Add Company to Monthly Monitoring</h2>
        <form onSubmit={handleAdd} className="mt-4 grid gap-3 sm:grid-cols-12">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Company name"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-5"
          />
          <input
            type="text"
            value={website}
            onChange={(e) => setWebsite(e.target.value)}
            placeholder="Website (optional)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-4"
          />
          <button
            type="submit"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 sm:col-span-3"
          >
            Enable Monitoring
          </button>
        </form>
      </section>

      {/* Monitored Companies Table */}
      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 px-6 py-4">
          <h2 className="text-base font-semibold text-slate-900">Monitored Companies</h2>
        </div>
        {loading ? (
          <div className="px-6 py-8 text-center text-sm text-slate-500">Loading...</div>
        ) : companies.length === 0 ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">
            No companies enrolled in monthly monitoring yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-6 py-3">Company</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Last Run</th>
                  <th className="px-4 py-3">Next Run</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {companies.map((c) => (
                  <tr key={c.id}>
                    <td className="px-6 py-3">
                      <div className="font-medium text-slate-900">{c.company_name}</div>
                      {c.website && <div className="text-xs text-slate-500">{c.website}</div>}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          c.monitoring_enabled
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {c.monitoring_enabled ? "Enabled" : "Paused"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">{formatDate(c.last_run_at)}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">{formatDate(c.next_run_at)}</td>
                    <td className="px-6 py-3 text-right">
                      <div className="inline-flex gap-2">
                        <button
                          type="button"
                          onClick={() => handleToggle(c)}
                          className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          {c.monitoring_enabled ? "Pause" : "Resume"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleTrigger(c)}
                          className="rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                        >
                          Run Now
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

export default function ChangesPage() {
  return (
    <Suspense fallback={<div className="py-12 text-center text-sm text-slate-500">Loading...</div>}>
      <ChangesContent />
    </Suspense>
  );
}
