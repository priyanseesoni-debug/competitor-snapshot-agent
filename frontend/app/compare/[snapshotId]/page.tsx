"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ComparisonTable,
  compareCompetitors,
  getSafeHref,
  getSuggestedCompetitors,
} from "@/lib/api";

interface EditableCompetitor {
  name: string;
  website: string;
  reason?: string;
}

export default function ComparePage() {
  const params = useParams<{ snapshotId: string }>();
  const snapshotId = params.snapshotId;

  const [primaryCompany, setPrimaryCompany] = useState("Target Company");
  const [items, setItems] = useState<EditableCompetitor[]>([]);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [table, setTable] = useState<ComparisonTable | null>(null);

  useEffect(() => {
    getSuggestedCompetitors(snapshotId)
      .then((data) => {
        setPrimaryCompany(data.primary_company || "Target Company");
        if (data.competitors.length > 0) {
          setItems(
            data.competitors.map((c) => ({
              name: c.name,
              website: c.website || "",
              reason: c.reason,
            }))
          );
        } else {
          setItems([{ name: "", website: "" }]);
        }
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Could not load suggested competitors.")
      )
      .finally(() => setLoading(false));
  }, [snapshotId]);

  function updateItem(idx: number, field: "name" | "website", value: string) {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, [field]: value } : it)));
  }

  function removeItem(idx: number) {
    setItems((prev) => prev.filter((_, i) => i !== idx));
  }

  function addItem() {
    if (items.length < 3) {
      setItems((prev) => [...prev, { name: "", website: "" }]);
    }
  }

  async function handleCompare(e: React.FormEvent) {
    e.preventDefault();
    const valid = items
      .map((i) => ({ name: i.name.trim(), website: i.website.trim() || null }))
      .filter((i) => i.name.length > 0);
    if (valid.length === 0) {
      setError("Add at least 1 competitor to compare.");
      return;
    }
    setError(null);
    setComparing(true);
    try {
      const result = await compareCompetitors(snapshotId, valid.slice(0, 3));
      setTable(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setComparing(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link href={`/snapshots/${snapshotId}`} className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← Back to Snapshot
        </Link>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-semibold text-slate-900">
          Compare {primaryCompany} vs Competitors
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Review or replace up to 3 competitors below. Each competitor is researched using the same
          bounded agent loop (no separate agents) with tighter free-tier limits.
        </p>

        {loading ? (
          <div className="py-8 text-sm text-slate-500">Loading suggested competitors...</div>
        ) : (
          <form onSubmit={handleCompare} className="mt-5 space-y-3">
            {items.map((item, idx) => (
              <div
                key={idx}
                className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-12"
              >
                <div className="sm:col-span-5">
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Competitor #{idx + 1} Name
                  </label>
                  <input
                    type="text"
                    value={item.name}
                    onChange={(e) => updateItem(idx, "name", e.target.value)}
                    placeholder="e.g. Jira"
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="sm:col-span-5">
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Website (optional)
                  </label>
                  <input
                    type="text"
                    value={item.website}
                    onChange={(e) => updateItem(idx, "website", e.target.value)}
                    placeholder="e.g. atlassian.com/software/jira"
                    className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="flex items-end sm:col-span-2">
                  <button
                    type="button"
                    onClick={() => removeItem(idx)}
                    disabled={items.length <= 1}
                    className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-40"
                  >
                    Remove
                  </button>
                </div>
                {item.reason && (
                  <p className="text-xs text-slate-500 sm:col-span-12">
                    Suggested because: {item.reason}
                  </p>
                )}
              </div>
            ))}

            <div className="flex flex-wrap items-center gap-3 pt-2">
              {items.length < 3 && (
                <button
                  type="button"
                  onClick={addItem}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  + Add Competitor
                </button>
              )}
              <button
                type="submit"
                disabled={comparing}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {comparing ? "Researching competitors..." : "Run Side-by-Side Comparison"}
              </button>
            </div>
          </form>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
      </section>

      {table && (
        <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 px-6 py-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Side-by-Side Comparison</h2>
                <p className="text-xs text-slate-500">{table.note}</p>
              </div>
              {table.token_usage && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-right text-xs">
                  <div className="text-slate-500">Combined Total Tokens</div>
                  <div className="font-bold tabular-nums text-slate-900">
                    {table.token_usage.combined_total_tokens.toLocaleString()}{" "}
                    <span className="font-normal text-slate-500">
                      ({table.token_usage.primary_total_tokens.toLocaleString()} main +{" "}
                      {table.token_usage.competitor_total_tokens.toLocaleString()} competitors)
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] border-collapse text-left text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="w-40 border-b border-slate-200 px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Criteria
                  </th>
                  {table.columns.map((col) => (
                    <th key={col.snapshot_id} className="border-b border-slate-200 px-4 py-3">
                      <div className="font-semibold text-slate-900">
                        {col.name}{" "}
                        {col.is_primary && (
                          <span className="ml-1 rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-medium text-white">
                            Primary
                          </span>
                        )}
                      </div>
                      <Link
                        href={`/snapshots/${col.snapshot_id}`}
                        className="text-xs font-normal text-blue-700 hover:underline"
                      >
                        Open snapshot →
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {table.rows.map((row) => (
                  <tr key={row.key} className="align-top">
                    <td className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      {row.label}
                    </td>
                    {row.cells.map((cell, idx) => (
                      <td key={idx} className="px-4 py-3 text-xs leading-relaxed text-slate-700">
                        <div>{cell.text}</div>
                        {cell.source_urls.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {cell.source_urls.slice(0, 3).map((u, ui) => (
                              <a
                                key={u}
                                href={getSafeHref(u)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700 hover:bg-blue-50"
                              >
                                source {ui + 1}
                              </a>
                            ))}
                          </div>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
