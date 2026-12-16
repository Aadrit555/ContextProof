import type { VerdictStatus } from "../types/api";

const STYLES: Record<VerdictStatus, string> = {
  PASS: "border-neutral-900 bg-neutral-900 text-white",
  BLOCK: "border-[#FF0000] bg-[#FF0000] text-white",
  INCONCLUSIVE: "border-neutral-400 bg-neutral-100 text-neutral-800",
  ERROR: "border-[#FF0000] bg-white text-[#FF0000]",
};

export function VerdictBadge({ status }: { status: VerdictStatus | null }) {
  if (!status) {
    return (
      <span className="inline-block border border-neutral-300 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-widest text-neutral-500">
        UNGRADED
      </span>
    );
  }
  return (
    <span
      className={`inline-block border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-widest ${STYLES[status]}`}
    >
      {status}
    </span>
  );
}
