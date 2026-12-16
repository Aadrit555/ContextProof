import { useState } from "react";
import { motion } from "motion/react";
import { api } from "../api/client";
import type {
  BaselineItem,
  ComparisonData,
  RunDetailResponse,
  RunSummaryItem,
} from "../types/api";
import { VerdictBadge } from "./VerdictBadge";

interface BaselinesWorkspaceProps {
  baselinesDir: string;
  configuredPath: string | null;
  baselines: BaselineItem[];
  runs: RunSummaryItem[];
  onRefresh: () => Promise<void>;
}

export function BaselinesWorkspace({
  baselinesDir,
  configuredPath,
  baselines,
  runs,
  onRefresh,
}: BaselinesWorkspaceProps) {
  const [pinName, setPinName] = useState("main");
  const [pinRunId, setPinRunId] = useState(runs[0]?.run_id ?? "");
  const [cmpBaseline, setCmpBaseline] = useState(baselines[0]?.name ?? "main");
  const [cmpRunId, setCmpRunId] = useState(runs[0]?.run_id ?? "");
  const [cmpResult, setCmpResult] = useState<{
    comparison: ComparisonData;
    verdict: RunDetailResponse["verdict"];
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const handleSave = async () => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await api.createBaseline(pinName, pinRunId || undefined);
      setMsg(`Saved baseline '${res.name}' at ${res.path}`);
      await onRefresh();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!cmpRunId) {
      setErr("Select a candidate run to compare.");
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      const res = await api.compareRuns(cmpBaseline, cmpRunId);
      setCmpResult(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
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
          Regression Qualification
        </p>
        <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
          Baselines &amp; Paired Comparison
        </h1>
        <p className="text-xs text-neutral-500 mt-2 font-mono">
          Directory: {baselinesDir} · Configured: {configuredPath ?? "unset"}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pin Baseline */}
        <div className="border border-neutral-200 bg-neutral-50 p-5 space-y-4">
          <h2 className="font-italiana text-2xl text-neutral-900">Pin New Baseline</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label>
              <span className="block uppercase tracking-wider text-neutral-500 mb-1">
                Baseline Name
              </span>
              <input
                type="text"
                value={pinName}
                onChange={(e) => setPinName(e.target.value)}
                className="w-full border border-neutral-300 bg-white px-3 py-2"
              />
            </label>
            <label>
              <span className="block uppercase tracking-wider text-neutral-500 mb-1">
                Source Run
              </span>
              <select
                value={pinRunId}
                onChange={(e) => setPinRunId(e.target.value)}
                className="w-full border border-neutral-300 bg-white px-3 py-2"
              >
                <option value="">Latest run</option>
                {runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    {r.run_id} ({r.model_id})
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button
            type="button"
            disabled={busy || runs.length === 0}
            onClick={handleSave}
            className="bg-neutral-900 text-white px-5 py-2 text-xs uppercase tracking-[0.2em] hover:bg-[#FF0000] disabled:opacity-40 cursor-pointer"
          >
            Save Baseline
          </button>
        </div>

        {/* Compare */}
        <div className="border border-neutral-200 bg-neutral-50 p-5 space-y-4">
          <h2 className="font-italiana text-2xl text-neutral-900">Compare Candidate</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label>
              <span className="block uppercase tracking-wider text-neutral-500 mb-1">
                Baseline
              </span>
              <select
                value={cmpBaseline}
                onChange={(e) => setCmpBaseline(e.target.value)}
                className="w-full border border-neutral-300 bg-white px-3 py-2"
              >
                {baselines.length === 0 ? (
                  <option value="">No baselines</option>
                ) : (
                  baselines.map((b) => (
                    <option key={b.name} value={b.name}>
                      {b.name} ({b.manifest.model_id})
                    </option>
                  ))
                )}
              </select>
            </label>
            <label>
              <span className="block uppercase tracking-wider text-neutral-500 mb-1">
                Candidate Run
              </span>
              <select
                value={cmpRunId}
                onChange={(e) => setCmpRunId(e.target.value)}
                className="w-full border border-neutral-300 bg-white px-3 py-2"
              >
                <option value="">Select run...</option>
                {runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    {r.run_id} ({r.model_id})
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button
            type="button"
            disabled={busy || baselines.length === 0 || runs.length === 0}
            onClick={handleCompare}
            className="bg-[#FF0000] text-white px-5 py-2 text-xs uppercase tracking-[0.2em] font-semibold hover:bg-neutral-900 disabled:opacity-40 cursor-pointer"
          >
            Run Comparison
          </button>
        </div>
      </div>

      {err && (
        <div className="border border-[#FF0000] bg-white p-3 text-xs text-[#FF0000]">{err}</div>
      )}
      {msg && (
        <div className="border border-neutral-900 bg-white p-3 text-xs text-neutral-900">{msg}</div>
      )}

      {cmpResult && (
        <div className="border border-neutral-200 bg-white p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <VerdictBadge status={cmpResult.verdict.status} />
              <span className="text-xs font-mono">
                Compatible: {String(cmpResult.comparison.compatible)} · Paired:{" "}
                {cmpResult.comparison.paired_count} · Accuracy Delta:{" "}
                {cmpResult.comparison.accuracy_delta ?? "—"}
              </span>
            </div>
            <span className="text-xs text-[#FF0000] font-semibold">
              {cmpResult.comparison.regressions.length} regression(s)
            </span>
          </div>
          {cmpResult.comparison.incompatibility_reasons.length > 0 && (
            <ul className="list-disc pl-5 text-xs text-[#FF0000]">
              {cmpResult.comparison.incompatibility_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          )}
          {cmpResult.comparison.regressions.length > 0 && (
            <div className="overflow-x-auto border border-neutral-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-neutral-50 border-b border-neutral-200 text-neutral-500">
                  <tr>
                    <th className="py-2 px-3">Variant</th>
                    <th className="py-2 px-3">Case</th>
                    <th className="py-2 px-3">Baseline</th>
                    <th className="py-2 px-3">Candidate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {cmpResult.comparison.regressions.map((reg) => (
                    <tr key={reg.variant_key}>
                      <td className="py-2 px-3 font-mono">{reg.variant_key}</td>
                      <td className="py-2 px-3">{reg.case_id}</td>
                      <td className="py-2 px-3">{String(reg.baseline_passed)}</td>
                      <td className="py-2 px-3 text-[#FF0000] font-semibold">
                        {String(reg.candidate_passed)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Existing Baselines List */}
      <div>
        <h2 className="font-italiana text-2xl text-neutral-900 mb-4">
          Saved Baselines ({baselines.length})
        </h2>
        {baselines.length === 0 ? (
          <div className="border border-dashed border-neutral-300 p-8 text-center text-sm text-neutral-600">
            No baseline JSON artifacts found in {baselinesDir}.
          </div>
        ) : (
          <div className="overflow-x-auto border border-neutral-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-neutral-50 border-b border-neutral-200 uppercase tracking-wider text-neutral-500">
                <tr>
                  <th className="py-3 px-4">Name</th>
                  <th className="py-3 px-4">Run ID</th>
                  <th className="py-3 px-4">Model</th>
                  <th className="py-3 px-4">Tokenizer</th>
                  <th className="py-3 px-4">Accuracy</th>
                  <th className="py-3 px-4">Variants</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {baselines.map((b) => (
                  <tr key={b.name}>
                    <td className="py-3 px-4 font-semibold">{b.name}</td>
                    <td className="py-3 px-4 font-mono">{b.manifest.run_id}</td>
                    <td className="py-3 px-4">{b.manifest.model_id}</td>
                    <td className="py-3 px-4 font-mono">
                      {b.manifest.tokenizer.backend}:{b.manifest.tokenizer.name}
                    </td>
                    <td className="py-3 px-4">
                      {b.metrics.answer_accuracy.value !== null
                        ? `${(b.metrics.answer_accuracy.value * 100).toFixed(1)}%`
                        : "unavailable"}
                    </td>
                    <td className="py-3 px-4">{b.results_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </motion.div>
  );
}
