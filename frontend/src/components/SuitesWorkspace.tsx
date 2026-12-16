import { useState } from "react";
import { motion } from "motion/react";
import type { SourceDocItem, SuiteCaseItem } from "../types/api";

interface SuitesWorkspaceProps {
  suiteHash: string;
  corpusHash: string;
  cases: SuiteCaseItem[];
  sources: SourceDocItem[];
}

export function SuitesWorkspace({
  suiteHash,
  corpusHash,
  cases,
  sources,
}: SuitesWorkspaceProps) {
  const [familyFilter, setFamilyFilter] = useState<string>("all");
  const families = Array.from(new Set(cases.map((c) => c.task_family)));
  const visibleCases =
    familyFilter === "all"
      ? cases
      : cases.filter((c) => c.task_family === familyFilter);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="space-y-10"
    >
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-200 pb-6">
        <div>
          <p className="text-[11px] uppercase tracking-[0.25em] text-[#FF0000] font-semibold mb-2">
            Deterministic Contracts
          </p>
          <h1 className="font-italiana text-4xl sm:text-5xl text-neutral-900">
            Suites &amp; Source Corpus
          </h1>
        </div>
        <div className="text-xs font-mono text-neutral-500">
          <div>suite: {suiteHash.slice(0, 12) || "—"}</div>
          <div>corpus: {corpusHash.slice(0, 12) || "—"}</div>
        </div>
      </div>

      {/* Filter Pills */}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setFamilyFilter("all")}
          className={`px-3.5 py-1.5 text-xs uppercase tracking-[0.16em] border cursor-pointer ${
            familyFilter === "all"
              ? "border-[#FF0000] bg-[#FF0000] text-white"
              : "border-neutral-300 bg-white text-neutral-700 hover:border-neutral-900"
          }`}
        >
          All ({cases.length})
        </button>
        {families.map((fam) => (
          <button
            key={fam}
            type="button"
            onClick={() => setFamilyFilter(fam)}
            className={`px-3.5 py-1.5 text-xs uppercase tracking-[0.16em] border cursor-pointer ${
              familyFilter === fam
                ? "border-[#FF0000] bg-[#FF0000] text-white"
                : "border-neutral-300 bg-white text-neutral-700 hover:border-neutral-900"
            }`}
          >
            {fam}
          </button>
        ))}
      </div>

      {/* Cases Table */}
      <div className="overflow-x-auto border border-neutral-200">
        <table className="w-full text-left text-xs">
          <thead className="bg-neutral-50 border-b border-neutral-200 uppercase tracking-[0.16em] text-neutral-500">
            <tr>
              <th className="py-3 px-4">Case ID</th>
              <th className="py-3 px-4">Family</th>
              <th className="py-3 px-4">Severity</th>
              <th className="py-3 px-4">Question</th>
              <th className="py-3 px-4">Gold Contract</th>
              <th className="py-3 px-4">Required Evidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-200">
            {visibleCases.map((c) => (
              <tr key={c.case_id} className="hover:bg-neutral-50 align-top">
                <td className="py-3 px-4 font-mono font-semibold">{c.case_id}</td>
                <td className="py-3 px-4">{c.task_family}</td>
                <td className="py-3 px-4 uppercase tracking-wider">
                  <span
                    className={
                      c.severity === "critical"
                        ? "text-[#FF0000] font-semibold"
                        : "text-neutral-700"
                    }
                  >
                    {c.severity}
                  </span>
                </td>
                <td className="py-3 px-4 max-w-md text-neutral-800">{c.question}</td>
                <td className="py-3 px-4 font-mono">
                  {c.answerable
                    ? `${c.answer_contract.type}: ${JSON.stringify(c.answer_contract.value)}`
                    : "unanswerable (ABSTAIN)"}
                </td>
                <td className="py-3 px-4 font-mono text-neutral-600">
                  {c.required_evidence_ids.join(", ") || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Corpus Sources */}
      <div>
        <h2 className="font-italiana text-2xl text-neutral-900 mb-4">
          Verified Source Documents ({sources.length})
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sources.map((s) => (
            <div key={s.source_id} className="border border-neutral-200 bg-neutral-50 p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-neutral-900">
                  {s.source_id}
                </span>
                <span className="font-mono text-[11px] text-neutral-500">
                  sha256:{s.content_hash.slice(0, 10)}
                </span>
              </div>
              <div className="text-xs font-semibold text-neutral-700">
                {s.title}{" "}
                {s.revision ? `(${s.revision}${s.effective_date ? `, ${s.effective_date}` : ""})` : ""}
              </div>
              <p className="text-xs text-neutral-600 leading-relaxed">{s.content}</p>
            </div>
          ))}
        </div>
      </div>
    </motion.div>
  );
}
