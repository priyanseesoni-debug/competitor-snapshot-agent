export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export interface CompanyCandidate {
  name: string;
  website: string;
  domain: string;
  industry?: string | null;
  location?: string | null;
  description?: string;
  source_url?: string;
}

export interface ResearchRun {
  id: string;
  company_name: string;
  website: string | null;
  status: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  model_used: string | null;
  estimated_cost: string | number;
  stop_reason: string | null;
  created_at: string;
  completed_at: string | null;
  latest_snapshot_id: string | null;
  disambiguation_candidates: CompanyCandidate[] | null;
}

export interface AgentStep {
  id: string;
  run_id: string;
  step_number: number;
  tool_name: string;
  input: Record<string, unknown> | null;
  output: Record<string, unknown> | null;
  tokens: number;
  status: string;
  created_at: string;
}

export interface ClaimItem {
  statement: string;
  source_urls: string[];
}

export interface ProductItem {
  name: string;
  description: string;
  source_urls: string[];
}

export interface CompetitorItem {
  name: string;
  website: string | null;
  reason: string;
  source_urls: string[];
}

export interface NewsItem {
  title: string;
  date: string | null;
  summary: string;
  source_urls: string[];
}

export interface ConflictItem {
  topic: string;
  description: string;
  source_urls: string[];
}

export interface SourceItem {
  url: string;
  title?: string;
  snippet?: string;
  published_date?: string | null;
  fetched?: boolean;
}

export interface InjectionWarning {
  url: string;
  signals: string[];
  source: string;
}

export interface SnapshotReportData {
  company_identity: {
    name: string;
    website: string | null;
    domain: string | null;
    industry: string | null;
    location: string | null;
  };
  company_overview: { status: string; summary: string; claims: ClaimItem[] };
  products_services: { status: string; summary: string; items: ProductItem[] };
  pricing: { status: string; summary: string; claims: ClaimItem[] };
  target_audience: { status: string; summary: string; claims: ClaimItem[] };
  competitors: { status: string; summary: string; items: CompetitorItem[] };
  recent_news: { status: string; summary: string; items: NewsItem[] };
  conflicts: ConflictItem[];
  research_gaps: string[];
  sources: SourceItem[];
  injection_warnings: InjectionWarning[];
  stop_reason: string;
  metrics: {
    searches_used: number;
    fetches_used: number;
    llm_calls_used: number;
    elapsed_seconds: number;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    model_used: string;
    estimated_cost: string;
  };
}

export interface SnapshotRecord {
  id: string;
  run_id: string;
  report_data: SnapshotReportData;
  created_at: string;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // keep fallback message
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function listRuns(): Promise<ResearchRun[]> {
  const res = await fetch(`${API_BASE_URL}/api/runs`, { cache: "no-store" });
  return handleResponse<ResearchRun[]>(res);
}

export async function createRun(companyName: string, website?: string): Promise<ResearchRun> {
  const res = await fetch(`${API_BASE_URL}/api/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      company_name: companyName.trim(),
      website: website?.trim() || null,
    }),
  });
  return handleResponse<ResearchRun>(res);
}

export async function getRun(runId: string): Promise<ResearchRun> {
  const res = await fetch(`${API_BASE_URL}/api/runs/${runId}`, { cache: "no-store" });
  return handleResponse<ResearchRun>(res);
}

export async function getRunSteps(runId: string): Promise<AgentStep[]> {
  const res = await fetch(`${API_BASE_URL}/api/runs/${runId}/steps`, { cache: "no-store" });
  return handleResponse<AgentStep[]>(res);
}

export async function selectCompany(
  runId: string,
  companyName: string,
  website: string
): Promise<ResearchRun> {
  const res = await fetch(`${API_BASE_URL}/api/runs/${runId}/select-company`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ company_name: companyName, website }),
  });
  return handleResponse<ResearchRun>(res);
}

export async function rerunResearch(runId: string): Promise<ResearchRun> {
  const res = await fetch(`${API_BASE_URL}/api/runs/${runId}/rerun`, {
    method: "POST",
  });
  return handleResponse<ResearchRun>(res);
}

export async function getSnapshot(snapshotId: string): Promise<SnapshotRecord> {
  const res = await fetch(`${API_BASE_URL}/api/snapshots/${snapshotId}`, {
    cache: "no-store",
  });
  return handleResponse<SnapshotRecord>(res);
}

export function formatCost(value: string | number | undefined): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num) || num === 0) return "$0.00 (Free tier)";
  return `$${num.toFixed(6)}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}

export function getSafeHref(url: string): string {
  try {
    const parsed = new URL(url);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.toString();
    }
  } catch {
    // invalid URL
  }
  return "#";
}
