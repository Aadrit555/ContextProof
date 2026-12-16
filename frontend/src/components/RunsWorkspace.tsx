import { useState } from "react";
import { motion } from "motion/react";
import { api } from "../api/client";
import type {
  BaselineItem,
  RunDetailResponse,
  RunPlanData,
  RunSummaryItem,
} from "../types/api";
import { RunDetailPanel } from "./RunDetailPanel";
import { VerdictBadge } from "./VerdictBadge";

interface RunsWorkspaceProps {
  runs: RunSummaryItem[];
  baselines: BaselineItem[];
  selectedRunId: string | null;
  selectedDetail: RunDetailResponse | null;
  onSelectRun: (runId: string) => void;
  onRefresh: (selectRunId?: string) => Promise<void>;
}

export function RunsWorkspace({
  runs,
  baselines,
  selectedRunId,
  selectedDetail,
  onSelectRun,
  onRefresh,
}: RunsWorkspaceProps) {
  const [profile, setProfile] = useState("pr-smoke");
  const [contextLimit, setContextLimit] = useState("16384");
  const [safetyMargin, setSafetyMargin] = useState("0.08");
  const [maxRetries, setMaxRetries] = useState("2");
  const [maxCases, setMaxCases] = useState("");
  const [baselineName, setBaselineName] = useState("");
  const [planPreview, setPlanPreview] = useState<RunPlanData | null>(null);
  const [planWarnings, setPlanWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const buildPayload = () => ({
    profile,
    context_limit: contextLimit ? Number(contextLimit) : undefined,
    token_safety_margin: safetyMargin ? Number(safetyMargin) : 0,
    max_retries: maxRetries ? Number(maxRetries) : 2,
    max_cases: maxCases ? Number(maxCases) : undefined,
    baseline: baselineName || undefined,
  });

  const handlePlan = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.planRun(buildPayload());
      setPlanPreview(res.plan);
      setPlanWarnings(res.warnings);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const handleRun = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const detail = await api.executeRun(buildPayload());
      setStatusMsg(
        `Completed ${detail.manifest.run_id} with verdict ${detail.verdict.status}`
      );
      await onRefresh(detail.manifest.run_id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const handleResume = async (runId: string) => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const detail = await api.resumeRun(runId);
      setStatusMsg(
        `Resumed ${detail.manifest.run_id} → verdict ${detail.verdict.status}`
      );
      await onRefresh(detail.manifest.run_id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const handlePinBaseline = async (runId: string) => {
    const name = window.prompt("Baseline name (e.g. main):", "main");
    if (!name) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await api.createBaseline(name, runId);
      setStatusMsg(`Saved baseline '${res.name}' from ${res.run_id}`);
      await onRefresh(runId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-10"
    >
      <div className="border-b border-neutral-200 pb-6">
        <p className="text-[11px] uppercase tracking-[0.25em] text-[#FF0000] font-semibold mb-2">
          Execution &amp; Diagnostics
        </p>
        <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
          Runs &amp; New Evaluation
        </h1>
      </div>

      {/* New Evaluation Planner + Runner */}
      <div className="border border-neutral-200 bg-neutral-50 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-italiana text-2xl text-neutral-900">
            Configure Evaluation Run
          </h2>
          <span className="text-xs text-neutral-500">
            Preflight plan costs 0 inference tokens
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-4 text-xs">
          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Profile
            </span>
            <select
              value={profile}
              onChange={(e) => setProfile(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            >
              <option value="pr-smoke">pr-smoke</option>
              <option value="extended">extended</option>
              <option value="rope-yarn">rope-yarn</option>
            </select>
          </label>

          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Context Limit
            </span>
            <input
              type="number"
              value={contextLimit}
              onChange={(e) => setContextLimit(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            />
          </label>

          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Safety Margin (0–0.5)
            </span>
            <input
              type="number"
              step="0.01"
              min="0"
              max="0.5"
              value={safetyMargin}
              onChange={(e) => setSafetyMargin(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            />
          </label>

          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Max Retries
            </span>
            <input
              type="number"
              min="0"
              max="10"
              value={maxRetries}
              onChange={(e) => setMaxRetries(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            />
          </label>

          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Max Cases (Opt)
            </span>
            <input
              type="number"
              min="1"
              placeholder="Profile default"
              value={maxCases}
              onChange={(e) => setMaxCases(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            />
          </label>

          <label className="block">
            <span className="block uppercase tracking-wider text-neutral-500 mb-1">
              Baseline Compare
            </span>
            <select
              value={baselineName}
              onChange={(e) => setBaselineName(e.target.value)}
              className="w-full border border-neutral-300 bg-white px-3 py-2"
            >
              <option value="">Config default</option>
              {baselines.map((b) => (
                <option key={b.name} value={b.name}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={handlePlan}
            className="border border-neutral-900 bg-white text-neutral-900 px-5 py-2 text-xs uppercase tracking-[0.2em] font-semibold hover:bg-neutral-900 hover:text-white disabled:opacity-50 cursor-pointer"
          >
            {busy ? "Working..." : "Plan Budget"}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleRun}
            className="bg-[#FF0000] text-white px-5 py-2 text-xs uppercase tracking-[0.2em] font-semibold hover:bg-neutral-900 disabled:opacity-50 cursor-pointer"
          >
            {busy ? "Running..." : "Execute Live Run"}
          </button>
        </div>

        {errorMsg && (
          <div className="border border-[#FF0000] bg-white p-3 text-xs text-[#FF0000]">
            {errorMsg}
          </div>
        )}
        {statusMsg && (
          <div className="border border-neutral-900 bg-white p-3 text-xs text-neutral-900">
            {statusMsg}
          </div>
        )}

        {planPreview && (
          <div className="border border-neutral-200 bg-white p-4 text-xs space-y-2">
            <div className="font-semibold uppercase tracking-wider text-neutral-700">
              Preflight Plan · {planPreview.plan_id} ({planPreview.profile_name})
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-1">
              <div>
                <span className="text-neutral-500 block">Planned Requests</span>
                <strong>{planPreview.total_requests}</strong>
              </div>
              <div>
                <span className="text-neutral-500 block">Raw Est. Input</span>
                <strong>{planPreview.estimated_input_tokens.toLocaleString()}</strong>
              </div>
              <div>
                <span className="text-neutral-500 block">Safety Margin</span>
                <strong>
                  +{(planPreview.token_safety_margin * 100).toFixed(1)}% (
                  {planPreview.safety_margin_tokens.toLocaleString()})
                </strong>
              </div>
              <div>
                <span className="text-neutral-500 block">Effective Input</span>
                <strong>
                  {planPreview.effective_estimated_input_tokens.toLocaleString()}
                </strong>
              </div>
              <div>
                <span className="text-neutral-500 block">Min Remaining Cap</span>
                <strong
                  className={
                    planPreview.min_remaining_capacity_tokens < 0
                      ? "text-[#FF0000]"
                      : ""
                  }
                >
                  {planPreview.min_remaining_capacity_tokens.toLocaleString()} /{" "}
                  {planPreview.model_context_limit.toLocaleString()}
                </strong>
              </div>
            </div>
            {planWarnings.length > 0 && (
              <ul className="list-disc pl-5 text-[#FF0000] pt-1">
                {planWarnings.map((w, idx) => (
                  <li key={idx}>{w}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>

      {/* Persisted Runs Table */}
      <div>
        <h2 className="font-italiana text-2xl text-neutral-900 mb-4">
          Persisted Runs ({runs.length})
        </h2>
        {runs.length === 0 ? (
          <div className="border border-dashed border-neutral-300 p-8 text-center text-sm text-neutral-600">
            No runs saved yet. Configure environment variables (`CONTEXTPROOF_BASE_URL`, `CONTEXTPROOF_MODEL`) and click Execute Live Run, or run `contextproof run` via CLI.
          </div>
        ) : (
          <div className="overflow-x-auto border border-neutral-200">
            <table className="w-full text-left text-sm">
              <thead className="bg-neutral-50 border-b border-neutral-200 text-[11px] uppercase tracking-[0.16em] text-neutral-500">
                <tr>
                  <th className="py-3 px-4">Run ID</th>
                  <th className="py-3 px-4">Verdict</th>
                  <th className="py-3 px-4">Model</th>
                  <th className="py-3 px-4">Coverage</th>
                  <th className="py-3 px-4">Accuracy</th>
                  <th className="py-3 px-4">Regressions</th>
                  <th className="py-3 px-4">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {runs.map((r) => {
                  const active = selectedRunId === r.run_id;
                  return (
                    <tr
                      key={r.run_id}
                      onClick={() => onSelectRun(r.run_id)}
                      className={`cursor-pointer ${
                        active ? "bg-red-50/50" : "hover:bg-neutral-50"
                      }`}
                    >
                      <td className="py-3 px-4 font-mono text-xs">{r.run_id}</td>
                      <td className="py-3 px-4">
                        <VerdictBadge status={r.verdict} />
                      </td>
                      <td className="py-3 px-4">{r.model_id}</td>
                      <td className="py-3 px-4">
                        {r.coverage_ratio !== null
                          ? `${(r.coverage_ratio * 100).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td className="py-3 px-4">
                        {r.answer_accuracy !== null
                          ? `${(r.answer_accuracy * 100).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td className="py-3 px-4">{r.regressions_count}</td>
                      <td className="py-3 px-4 text-xs text-neutral-500">
                        {r.created_at.slice(0, 19).replace("T", " ")}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Selected Run Detail */}
      {selectedDetail && (
        <RunDetailPanel
          detail={selectedDetail}
          busy={busy}
          onResume={handleResume}
          onPinBaseline={handlePinBaseline}
        />
      )}
    </motion.div>
  );
}
