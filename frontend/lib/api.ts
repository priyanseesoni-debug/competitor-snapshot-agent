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

export interface CompetitorRunSummary {
  id: string;
  company_name: string;
  website: string | null;
  status: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost: string | number;
  stop_reason: string | null;
  created_at: string;
  completed_at: string | null;
  latest_snapshot_id: string | null;
}

export interface ResearchRun {
  id: string;
  parent_run_id?: string | null;
  company_name: string;
  website: string | null;
  status: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  competitor_tokens?: number;
  combined_total_tokens?: number;
  model_used: string | null;
  estimated_cost: string | number;
  stop_reason: string | null;
  created_at: string;
  completed_at: string | null;
  latest_snapshot_id: string | null;
  disambiguation_candidates: CompanyCandidate[] | null;
  competitor_runs?: CompetitorRunSummary[];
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
  research_checkpoints?: Record<string, string>;
  competitor_analysis_usage?: CompetitorAnalysisUsage;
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

export interface SuggestedCompetitor {
  name: string;
  website: string | null;
  reason?: string;
  source_urls?: string[];
}

export interface CompetitorAnalysisUsage {
  primary_input_tokens: number;
  primary_output_tokens: number;
  primary_total_tokens: number;
  competitor_input_tokens: number;
  competitor_output_tokens: number;
  competitor_total_tokens: number;
  combined_total_tokens: number;
  competitors: {
    name: string;
    run_id: string;
    snapshot_id: string;
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    estimated_cost: string;
    status: string;
    stop_reason: string;
  }[];
}

export interface ComparisonTable {
  primary_company: string;
  competitors_compared: number;
  note: string;
  token_usage?: CompetitorAnalysisUsage;
  columns: {
    name: string;
    website: string | null;
    run_id: string;
    snapshot_id: string;
    is_primary: boolean;
  }[];
  rows: {
    key: string;
    label: string;
    cells: { text: string; source_urls: string[] }[];
  }[];
}

export interface MonitoredCompany {
  id: string;
  company_name: string;
  website: string | null;
  monitoring_enabled: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  created_at: string;
}

export interface ChangeReport {
  has_previous: boolean;
  message?: string;
  old_snapshot_id?: string;
  new_snapshot_id?: string;
  old_created_at?: string;
  new_created_at?: string;
  no_meaningful_changes?: boolean;
  newly_discovered?: { section: string; detail: string; source_urls: string[]; note: string }[];
  pricing_changes?: {
    previous: string;
    current: string;
    previous_date: string;
    current_date: string;
    previous_source_urls: string[];
    current_source_urls: string[];
  }[];
  new_services?: { name: string; description: string; source_urls: string[] }[];
  new_announcements?: { title: string; date: string | null; summary: string; source_urls: string[] }[];
  removed_or_unavailable?: { section: string; previous_summary: string; source_urls: string[] }[];
}

export async function getSuggestedCompetitors(
  snapshotId: string
): Promise<{ snapshot_id: string; primary_company: string; competitors: SuggestedCompetitor[] }> {
  const res = await fetch(`${API_BASE_URL}/api/snapshots/${snapshotId}/suggested-competitors`, {
    cache: "no-store",
  });
  return handleResponse(res);
}

export async function compareCompetitors(
  snapshotId: string,
  competitors: { name: string; website?: string | null }[]
): Promise<ComparisonTable> {
  const res = await fetch(`${API_BASE_URL}/api/snapshots/${snapshotId}/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ competitors }),
  });
  return handleResponse<ComparisonTable>(res);
}

export async function getSnapshotChanges(snapshotId: string): Promise<ChangeReport> {
  const res = await fetch(`${API_BASE_URL}/api/snapshots/${snapshotId}/changes`, {
    cache: "no-store",
  });
  return handleResponse<ChangeReport>(res);
}

export async function listMonitoredCompanies(): Promise<MonitoredCompany[]> {
  const res = await fetch(`${API_BASE_URL}/api/monitored-companies`, { cache: "no-store" });
  return handleResponse<MonitoredCompany[]>(res);
}

export async function createMonitoredCompany(
  companyName: string,
  website?: string
): Promise<MonitoredCompany> {
  const res = await fetch(`${API_BASE_URL}/api/monitored-companies`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ company_name: companyName.trim(), website: website?.trim() || null }),
  });
  return handleResponse<MonitoredCompany>(res);
}

export async function toggleMonitoredCompany(
  companyId: string,
  enabled: boolean
): Promise<MonitoredCompany> {
  const res = await fetch(`${API_BASE_URL}/api/monitored-companies/${companyId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ monitoring_enabled: enabled }),
  });
  return handleResponse<MonitoredCompany>(res);
}

export async function triggerMonitoredRun(companyId: string): Promise<ResearchRun> {
  const res = await fetch(`${API_BASE_URL}/api/monitored-companies/${companyId}/trigger`, {
    method: "POST",
  });
  return handleResponse<ResearchRun>(res);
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
