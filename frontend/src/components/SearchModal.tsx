import { useEffect, useMemo, useRef, useState } from "react";
import {
  DOWNLOAD_ARTIFACTS,
  EVALUATION_SCALE_TIERS,
  FAQ_ITEMS,
  QUICKSTART_STEPS,
  VERDICTS,
} from "../data/showcaseContent";

interface SearchEntry {
  id: string;
  category: string;
  title: string;
  detail: string;
  href: string;
}

const ALL_ENTRIES: SearchEntry[] = [
  ...DOWNLOAD_ARTIFACTS.map((a) => ({
    id: `dl-${a.id}`,
    category: "Download",
    title: a.title,
    detail: `${a.filename} — ${a.description}`,
    href: "#download",
  })),
  ...QUICKSTART_STEPS.map((s) => ({
    id: `qs-${s.step}`,
    category: "CLI Workflow",
    title: `${s.step} · ${s.title}`,
    detail: `${s.summary} (${s.command})`,
    href: "#quickstart",
  })),
  ...VERDICTS.map((v) => ({
    id: `vd-${v.code}`,
    category: "Exit Code",
    title: `${v.label} (exit ${v.code})`,
    detail: v.detail,
    href: "#what-it-is",
  })),
  ...EVALUATION_SCALE_TIERS.map((t) => ({
    id: `sc-${t.tokens}`,
    category: "Eval Scale",
    title: `${t.tokens.toLocaleString()} tokens (${t.profile})`,
    detail: t.note,
    href: "#scale",
  })),
  ...FAQ_ITEMS.map((f) => ({
    id: `faq-${f.id}`,
    category: "More Info",
    title: f.question,
    detail: f.answer,
    href: "#faq",
  })),
];

export function SearchModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [rawQuery, setRawQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(rawQuery.trim().toLowerCase());
    }, 150);
    return () => window.clearTimeout(timer);
  }, [rawQuery]);

  useEffect(() => {
    if (!open) return;
    setRawQuery("");
    setDebouncedQuery("");
    const focusTimer = window.setTimeout(() => inputRef.current?.focus(), 30);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  const matches = useMemo(() => {
    if (!debouncedQuery) return ALL_ENTRIES.slice(0, 8);
    return ALL_ENTRIES.filter(
      (entry) =>
        entry.title.toLowerCase().includes(debouncedQuery) ||
        entry.detail.toLowerCase().includes(debouncedQuery) ||
        entry.category.toLowerCase().includes(debouncedQuery)
    );
  }, [debouncedQuery]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Search ContextProof documentation and artifacts"
      className="no-print fixed inset-0 z-[70] bg-black/75 backdrop-blur-sm flex items-start justify-center p-4 sm:p-8 md:pt-20"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-2xl bg-[#FF0000] text-white rounded-2xl ring-2 ring-white/40 shadow-2xl overflow-hidden">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-white/25 bg-black/20">
          <span className="font-mono text-xs uppercase tracking-widest bg-white text-[#FF0000] px-2 py-0.5 rounded font-semibold">
            Search
          </span>
          <input
            ref={inputRef}
            type="search"
            value={rawQuery}
            onChange={(e) => setRawQuery(e.target.value)}
            placeholder="Search CLI commands, exit codes, downloads, more info..."
            className="flex-1 bg-transparent text-white placeholder:text-white/65 text-sm sm:text-base outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="px-2.5 py-1 rounded bg-black/30 hover:bg-black/50 text-xs font-mono text-white cursor-pointer"
          >
            ESC
          </button>
        </div>

        <div className="max-h-[60vh] overflow-y-auto divide-y divide-white/15">
          {matches.length === 0 ? (
            <div className="px-6 py-10 text-center text-sm text-white/85">
              No matches for <span className="font-mono font-semibold">{debouncedQuery}</span>. Try
              <code className="mx-1 px-1.5 py-0.5 rounded bg-black/30">resume-failed</code> or
              <code className="mx-1 px-1.5 py-0.5 rounded bg-black/30">margin</code>.
            </div>
          ) : (
            matches.map((item) => (
              <a
                key={item.id}
                href={item.href}
                onClick={onClose}
                className="block px-6 py-4 hover:bg-black/20 transition-colors"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-sm font-semibold text-white">{item.title}</span>
                  <span className="text-[10px] font-mono uppercase tracking-wider bg-white/90 text-[#FF0000] px-2 py-0.5 rounded-full font-semibold shrink-0">
                    {item.category}
                  </span>
                </div>
                <p className="text-xs text-white/85 line-clamp-2">{item.detail}</p>
              </a>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
export default SearchModal;
