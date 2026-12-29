import React from "react";

const STATUS_STYLES: Record<string, string> = {
  // Run / step statuses
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed_with_limits: "bg-amber-50 text-amber-700 border-amber-200",
  completed_partial_error: "bg-orange-50 text-orange-700 border-orange-200",
  running: "bg-blue-50 text-blue-700 border-blue-200",
  pending: "bg-slate-100 text-slate-700 border-slate-200",
  awaiting_disambiguation: "bg-purple-50 text-purple-700 border-purple-200",
  insufficient_info: "bg-amber-50 text-amber-700 border-amber-200",
  skipped: "bg-slate-100 text-slate-600 border-slate-200",
  limit_reached: "bg-amber-50 text-amber-700 border-amber-200",
  failed: "bg-red-50 text-red-700 border-red-200",

  // Evidence statuses
  Found: "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Partially found": "bg-amber-50 text-amber-700 border-amber-200",
  "Not found": "bg-slate-100 text-slate-600 border-slate-200",
  Conflicting: "bg-red-50 text-red-700 border-red-200",
  "Not checked": "bg-slate-100 text-slate-500 border-slate-200",
};

const LABELS: Record<string, string> = {
  completed_with_limits: "Completed (limit hit)",
  completed_partial_error: "Completed (API error)",
  awaiting_disambiguation: "Needs selection",
  insufficient_info: "Insufficient info",
  limit_reached: "Limit reached",
};

export function StatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = LABELS[status] || status.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${style}`}
    >
      {label}
    </span>
  );
}
