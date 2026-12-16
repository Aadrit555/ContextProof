import { useState } from "react";
import { motion } from "motion/react";
import type { RunDetailResponse, SliceMetric, VariantResultItem } from "../types/api";
import { VerdictBadge } from "./VerdictBadge";

interface RunDetailPanelProps {
  detail: RunDetailResponse;
  busy: boolean;
  onResume: (runId: string) => void;
  onPinBaseline: (runId: string) => void;
}

function fmtPct(val: number | null | undefined): string {
  if (val === null || val === undefined) return "unavailable";
  return `${(val * 100).toFixed(1)}%`;
}

function SliceTable({
  title,
  slices,
}: {
  title: string;
  slices: Record<string, SliceMetric>;
}) {
  const entries = Object.entries(slices);
  return (
    <div className="border border-neutral-200 bg-white">
      <div className="px-4 py-2.5 bg-neutral-50 border-b border-neutral-200 text-[11px] uppercase tracking-[0.18em] font-semibold text-neutral-600">
        {title}
      </div>
      <table className="w-full text-left text-xs">
        <thead className="border-b border-neutral-200 text-neutral-500">
          <tr>
            <th className="py-2 px-3">Slice</th>
            <th className="py-2 px-3">Done / Total</th>
            <th className="py-2 px-3">Accuracy</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100">
          {entries.map(([k, s]) => (
            <tr key={k}>
              <td className="py-2 px-3 font-mono">{k}</td>
              <td className="py-2 px-3">
                {s.completed} / {s.total}
                {s.errors > 0 ? ` (${s.errors} err)` : ""}
              </td>
              <td className="py-2 px-3 font-semibold">{fmtPct(s.accuracy)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RunDetailPanel({
  detail,
  busy,
  onResume,
  onPinBaseline,
}: RunDetailPanelProps) {
  const [selectedVariant, setSelectedVariant] = useState<VariantResultItem | null>(
    detail.results[0] ?? null
  );
  const [subTab, setSubTab] = useState<"variants" | "attempts">("variants");
  const [filterText, setFilterText] = useState("");

  const canResume =
    detail.metrics.total_errors > 0 || detail.metrics.coverage_ratio < 1.0;

  const filteredResults = detail.results.filter((r) => {
    if (!filterText.trim()) return true;
    const q = filterText.toLowerCase();
    return (
      r.variant_key.toLowerCase().includes(q) ||
      r.case_id.toLowerCase().includes(q) ||
      r.task_family.toLowerCase().includes(q) ||
      (r.execution_error ?? "").toLowerCase().includes(q)
    );
  });

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="border border-neutral-200 bg-white p-6 space-y-8"
    >
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-neutral-200 pb-5">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <VerdictBadge status={detail.verdict.status} />
            <span className="text-xs font-mono text-neutral-500">
              exit={detail.verdict.exit_code} · {detail.manifest.run_id}
            </span>
          </div>
          <h3 className="font-italiana text-3xl text-neutral-900">
            {detail.manifest.model_id}
          </h3>
          <p className="text-xs text-neutral-600 mt-1">
            {detail.verdict.reasons.join(" ")}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {canResume && (
            <button
              type="button"
              disabled={busy}
              onClick={() => onResume(detail.manifest.run_id)}
              className="bg-[#FF0000] text-white px-4 py-2 text-xs uppercase tracking-[0.18em] font-semibold hover:bg-neutral-900 disabled:opacity-50 cursor-pointer"
            >
              Resume Failed
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() => onPinBaseline(detail.manifest.run_id)}
            className="border border-neutral-900 text-neutral-900 px-4 py-2 text-xs uppercase tracking-[0.18em] font-semibold hover:bg-neutral-900 hover:text-white disabled:opacity-50 cursor-pointer"
          >
            Save as Baseline
          </button>
        </div>
      </div>

      {/* Metrics & Token Budget */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Coverage
          </div>
          <div className="text-lg font-semibold mt-1">
            {fmtPct(detail.metrics.coverage_ratio)}
          </div>
          <div className="text-[11px] text-neutral-500">
            {detail.metrics.total_completed}/{detail.metrics.total_planned} (
            {detail.metrics.total_errors} err)
          </div>
        </div>
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Answer Accuracy
          </div>
          <div className="text-lg font-semibold mt-1">
            {fmtPct(detail.metrics.answer_accuracy.value)}
          </div>
          <div className="text-[11px] text-neutral-500">
            {detail.metrics.answer_accuracy.numerator}/
            {detail.metrics.answer_accuracy.denominator}
          </div>
        </div>
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Abstention / Unsup
          </div>
          <div className="text-lg font-semibold mt-1">
            {fmtPct(detail.metrics.correct_abstention_rate.value)}
          </div>
          <div className="text-[11px] text-neutral-500">
            Unsup: {fmtPct(detail.metrics.unsupported_answer_rate.value)}
          </div>
        </div>
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Evidence / Retrieval
          </div>
          <div className="text-lg font-semibold mt-1">
            {detail.metrics.evidence_recall !== null
              ? detail.metrics.evidence_recall.toFixed(3)
              : "unavailable"}
          </div>
          <div className="text-[11px] text-neutral-500">
            Retr:{" "}
            {detail.metrics.retrieval_recall !== null
              ? detail.metrics.retrieval_recall.toFixed(3)
              : "unavailable"}
          </div>
        </div>
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Est. vs Server Tokens
          </div>
          <div className="text-sm font-semibold mt-1">
            Est {detail.metrics.total_local_input_tokens.toLocaleString()}
          </div>
          <div className="text-[11px] text-neutral-500">
            Srv:{" "}
            {detail.metrics.total_server_input_tokens !== null
              ? `${detail.metrics.total_server_input_tokens.toLocaleString()} in / ${detail.metrics.total_server_output_tokens ?? 0} out`
              : "unavailable"}
          </div>
        </div>
        <div className="border border-neutral-200 bg-neutral-50 p-3.5">
          <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">
            Margin &amp; Latency
          </div>
          <div className="text-sm font-semibold mt-1">
            +{(detail.metrics.token_safety_margin * 100).toFixed(1)}% margin
          </div>
          <div className="text-[11px] text-neutral-500">
            p50 {detail.metrics.latency_p50_ms ?? "—"}ms / p95{" "}
            {detail.metrics.latency_p95_ms ?? "—"}ms
          </div>
        </div>
      </div>

      {/* Slices */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <SliceTable title="By Task Family" slices={detail.metrics.by_task_family} />
        <SliceTable title="By Evidence Position" slices={detail.metrics.by_position} />
        <SliceTable title="By Length Ratio" slices={detail.metrics.by_length_ratio} />
        <SliceTable title="By Filler" slices={detail.metrics.by_filler} />
      </div>

      {/* Variants vs Attempts Subtabs */}
      <div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 pb-3 mb-4">
          <div className="flex gap-4">
            <button
              type="button"
              onClick={() => setSubTab("variants")}
              className={`text-xs uppercase tracking-[0.2em] pb-1 cursor-pointer ${
                subTab === "variants"
                  ? "border-b-2 border-[#FF0000] font-semibold text-neutral-900"
                  : "text-neutral-500"
              }`}
            >
              Variants ({detail.results.length})
            </button>
            <button
              type="button"
              onClick={() => setSubTab("attempts")}
              className={`text-xs uppercase tracking-[0.2em] pb-1 cursor-pointer ${
                subTab === "attempts"
                  ? "border-b-2 border-[#FF0000] font-semibold text-neutral-900"
                  : "text-neutral-500"
              }`}
            >
              Attempt History ({detail.attempts.length})
            </button>
          </div>
          {subTab === "variants" && (
            <input
              type="text"
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              placeholder="Filter case, variant, error..."
              className="border border-neutral-300 px-3 py-1.5 text-xs w-64 focus:outline-none focus:border-neutral-900"
            />
          )}
        </div>

        {subTab === "variants" ? (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 overflow-x-auto border border-neutral-200 max-h-[420px] overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-neutral-50 border-b border-neutral-200 text-neutral-500 uppercase tracking-wider">
                  <tr>
                    <th className="py-2.5 px-3">Variant</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Reason</th>
                    <th className="py-2.5 px-3">Tokens (Est/Srv)</th>
                    <th className="py-2.5 px-3">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {filteredResults.map((r) => {
                    const isSelected = selectedVariant?.variant_key === r.variant_key;
                    const statusLabel = r.execution_error
                      ? "ERROR"
                      : r.answer_grade?.passed
                        ? "PASS"
                        : "FAIL";
                    return (
                      <tr
                        key={r.variant_key}
                        onClick={() => setSelectedVariant(r)}
                        className={`cursor-pointer ${
                          isSelected ? "bg-red-50/60" : "hover:bg-neutral-50"
                        }`}
                      >
                        <td className="py-2 px-3 font-mono">{r.variant_key}</td>
                        <td className="py-2 px-3 font-semibold">
                          <span
                            className={
                              statusLabel === "PASS"
                                ? "text-neutral-900"
                                : "text-[#FF0000]"
                            }
                          >
                            {statusLabel}
                          </span>
                        </td>
                        <td className="py-2 px-3 text-neutral-600">
                          {r.execution_error
                            ? "execution_error"
                            : r.answer_grade?.reason ?? "—"}
                        </td>
                        <td className="py-2 px-3 font-mono">
                          {r.local_total_input_tokens} /{" "}
                          {r.server_input_tokens ?? "—"}
                        </td>
                        <td className="py-2 px-3">
                          {r.latency_ms !== null ? `${r.latency_ms}ms` : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="border border-neutral-200 bg-neutral-50 p-4 space-y-3 text-xs">
              <div className="text-[11px] uppercase tracking-[0.2em] font-semibold text-neutral-500">
                Variant Inspector
              </div>
              {selectedVariant ? (
                <>
                  <div className="font-mono text-[11px] break-all text-neutral-900">
                    {selectedVariant.variant_key}
                  </div>
                  <div>
                    <span className="font-semibold">Actual Positions:</span>{" "}
                    {selectedVariant.actual_positions.join(", ") || "none"}
                  </div>
                  <div>
                    <span className="font-semibold">Expected:</span>{" "}
                    <code className="bg-white px-1.5 py-0.5 border border-neutral-200">
                      {JSON.stringify(selectedVariant.answer_grade?.normalized_expected)}
                    </code>
                  </div>
                  <div>
                    <span className="font-semibold">Actual Normalized:</span>{" "}
                    <code className="bg-white px-1.5 py-0.5 border border-neutral-200">
                      {JSON.stringify(selectedVariant.answer_grade?.normalized_actual)}
                    </code>
                  </div>
                  <div>
                    <span className="font-semibold">Raw Response / Error:</span>
                    <pre className="mt-1 p-2.5 bg-white border border-neutral-200 whitespace-pre-wrap break-words max-h-40 overflow-y-auto text-[11px]">
                      {selectedVariant.execution_error ||
                        selectedVariant.raw_answer ||
                        "(empty)"}
                    </pre>
                  </div>
                </>
              ) : (
                <p className="text-neutral-500">Select a variant row to inspect.</p>
              )}
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto border border-neutral-200 max-h-[380px] overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-neutral-50 border-b border-neutral-200 text-neutral-500 uppercase tracking-wider">
                <tr>
                  <th className="py-2 px-3">Variant</th>
                  <th className="py-2 px-3">Attempt #</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Retry Reason</th>
                  <th className="py-2 px-3">Elapsed</th>
                  <th className="py-2 px-3">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {detail.attempts.map((a) => (
                  <tr key={a.attempt_id}>
                    <td className="py-2 px-3 font-mono">{a.variant_key}</td>
                    <td className="py-2 px-3">{a.attempt_number}</td>
                    <td className="py-2 px-3 font-semibold">
                      {a.success ? (
                        <span className="text-neutral-900">
                          OK ({a.status_code ?? 200})
                        </span>
                      ) : (
                        <span className="text-[#FF0000]">
                          FAIL ({a.status_code ?? a.error_type})
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 font-mono">{a.retry_reason ?? "—"}</td>
                    <td className="py-2 px-3">{a.elapsed_ms}ms</td>
                    <td className="py-2 px-3 text-neutral-600">
                      {a.error_message ?? "—"}
                    </td>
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
