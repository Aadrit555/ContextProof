import { motion } from "motion/react";
import type {
  BaselineItem,
  HealthResponse,
  NavSection,
  RunSummaryItem,
} from "../types/api";
import { VerdictBadge } from "./VerdictBadge";

interface WorkspaceOverviewProps {
  health: HealthResponse | null;
  runs: RunSummaryItem[];
  baselines: BaselineItem[];
  onNavigate: (section: NavSection, runId?: string) => void;
}

export function WorkspaceOverview({
  health,
  runs,
  baselines,
  onNavigate,
}: WorkspaceOverviewProps) {
  const latestRun = runs[0] ?? null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-12"
    >
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-200 pb-6">
        <div>
          <p className="text-[11px] uppercase tracking-[0.25em] text-[#FF0000] font-semibold mb-2">
            Qualification Workspace
          </p>
          <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
            System Overview
          </h1>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => onNavigate("runs")}
            className="bg-[#FF0000] text-white px-5 py-2.5 text-xs uppercase tracking-[0.2em] font-semibold hover:bg-neutral-900 transition-colors cursor-pointer"
          >
            New Evaluation
          </button>
          <button
            type="button"
            onClick={() => onNavigate("suites")}
            className="border border-neutral-300 bg-white text-neutral-900 px-5 py-2.5 text-xs uppercase tracking-[0.2em] hover:border-neutral-900 transition-colors cursor-pointer"
          >
            Inspect Suite
          </button>
        </div>
      </div>

      {/* Live Project Telemetry */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="border border-neutral-200 bg-neutral-50 p-5">
          <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-2">
            Project &amp; Grader
          </div>
          <div className="text-xl font-semibold text-neutral-900">
            {health ? health.project.name : "Engine offline"}
          </div>
          <div className="text-xs text-neutral-600 mt-1">
            {health
              ? `v${health.version} · Grader ${health.grader_version}`
              : "Start `contextproof serve` to connect"}
          </div>
        </div>

        <div className="border border-neutral-200 bg-neutral-50 p-5">
          <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-2">
            Suite &amp; Corpus
          </div>
          <div className="text-xl font-semibold text-neutral-900">
            {health ? `${health.suite_count} Cases / ${health.corpus_count} Docs` : "—"}
          </div>
          <div className="text-xs text-neutral-600 mt-1">
            {health ? `${health.tokenizer.backend}:${health.tokenizer.name}` : "Tokenizer pending"}
          </div>
        </div>

        <div className="border border-neutral-200 bg-neutral-50 p-5">
          <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-2">
            Persisted Runs
          </div>
          <div className="text-xl font-semibold text-neutral-900">{runs.length}</div>
          <div className="text-xs text-neutral-600 mt-1">
            {baselines.length} pinned baseline(s)
          </div>
        </div>

        <div className="border border-neutral-200 bg-neutral-50 p-5">
          <div className="text-[11px] uppercase tracking-[0.2em] text-neutral-500 mb-2">
            Latest Verdict
          </div>
          <div className="mt-1">
            {latestRun ? (
              <VerdictBadge status={latestRun.verdict} />
            ) : (
              <span className="text-sm text-neutral-500">No runs recorded yet</span>
            )}
          </div>
          <div className="text-xs text-neutral-600 mt-2">
            {latestRun ? `${latestRun.model_id} · ${latestRun.run_id}` : "Run an evaluation to populate"}
          </div>
        </div>
      </div>

      {/* Recent Runs Preview */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-italiana text-2xl text-neutral-900">Recent Evaluation Runs</h2>
          <button
            type="button"
            onClick={() => onNavigate("runs")}
            className="text-xs uppercase tracking-[0.2em] text-[#FF0000] hover:underline cursor-pointer"
          >
            View All Runs →
          </button>
        </div>

        {runs.length === 0 ? (
          <div className="border border-dashed border-neutral-300 bg-neutral-50 p-8 text-center">
            <p className="text-sm text-neutral-700 mb-2">
              No persisted evaluation runs found in the configured artifacts directory.
            </p>
            <p className="text-xs text-neutral-500">
              Preview a request plan or execute a live run from the Runs workspace.
            </p>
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
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {runs.slice(0, 5).map((r) => (
                  <tr key={r.run_id} className="hover:bg-neutral-50">
                    <td className="py-3 px-4 font-mono text-xs">{r.run_id}</td>
                    <td className="py-3 px-4">
                      <VerdictBadge status={r.verdict} />
                    </td>
                    <td className="py-3 px-4 text-neutral-800">{r.model_id}</td>
                    <td className="py-3 px-4">
                      {r.coverage_ratio !== null ? `${(r.coverage_ratio * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-3 px-4">
                      {r.answer_accuracy !== null ? `${(r.answer_accuracy * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-3 px-4">{r.regressions_count}</td>
                    <td className="py-3 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => onNavigate("runs", r.run_id)}
                        className="text-xs uppercase tracking-widest text-[#FF0000] hover:underline cursor-pointer"
                      >
                        Inspect
                      </button>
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
