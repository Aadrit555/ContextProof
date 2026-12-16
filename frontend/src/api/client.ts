import type {
  BaselineItem,
  ComparisonData,
  HealthResponse,
  RunDetailResponse,
  RunPlanData,
  RunSummaryItem,
  SourceDocItem,
  SuiteCaseItem,
} from "../types/api";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const msg =
      typeof data?.error === "string"
        ? data.error
        : `Request failed with HTTP ${resp.status}`;
    throw new Error(msg);
  }
  return data as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),
  listRuns: () => request<{ runs: RunSummaryItem[] }>("/api/runs"),
  getRun: (runId: string) =>
    request<RunDetailResponse>(`/api/runs/${encodeURIComponent(runId)}`),
  planRun: (payload: Record<string, unknown>) =>
    request<{ plan: RunPlanData; warnings: string[] }>("/api/plan", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  executeRun: (payload: Record<string, unknown>) =>
    request<RunDetailResponse>("/api/runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  resumeRun: (runId: string) =>
    request<RunDetailResponse>(`/api/runs/${encodeURIComponent(runId)}/resume`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  getSuites: () =>
    request<{
      suite_path: string;
      corpus_dir: string;
      suite_hash: string;
      corpus_hash: string;
      cases: SuiteCaseItem[];
      sources: SourceDocItem[];
    }>("/api/suites"),
  listBaselines: () =>
    request<{
      baselines_dir: string;
      configured_baseline_path: string | null;
      baselines: BaselineItem[];
    }>("/api/baselines"),
  createBaseline: (name: string, runId?: string) =>
    request<{ name: string; path: string; run_id: string }>("/api/baselines", {
      method: "POST",
      body: JSON.stringify({ name, run_id: runId || null }),
    }),
  compareRuns: (baseline: string, runId: string) =>
    request<{ comparison: ComparisonData; verdict: RunDetailResponse["verdict"] }>(
      "/api/compare",
      {
        method: "POST",
        body: JSON.stringify({ baseline, run_id: runId }),
      }
    ),
  getTargets: () =>
    request<{
      model: Record<string, unknown>;
      api_key_set: boolean;
      application: Record<string, unknown>;
      positional_profiles: Record<string, Record<string, unknown>>;
      warnings: string[];
    }>("/api/targets"),
  validateTargets: (probe = false) =>
    request<{
      valid: boolean;
      cases: number;
      sources: number;
      tokenizer: { backend: string; name: string };
      api_key_set: boolean;
      warnings: string[];
      probe: {
        url: string;
        status_code: number | null;
        ok: boolean;
        error?: string;
      } | null;
    }>("/api/targets/validate", {
      method: "POST",
      body: JSON.stringify({ probe }),
    }),
  getSettings: () =>
    request<{
      config_path: string;
      config_dir: string;
      resolved_output_dir: string;
      resolved_baselines_dir: string;
      config: Record<string, unknown>;
      warnings: string[];
    }>("/api/settings"),
};
