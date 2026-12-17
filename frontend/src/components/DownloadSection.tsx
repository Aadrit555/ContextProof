import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  DOWNLOAD_ARTIFACTS,
  GITHUB_URL,
  RELEASE_PAGE_URL,
  RELEASE_TAG,
  RELEASE_VERSION,
} from "../data/showcaseContent";

export function DownloadSection() {
  const reduced = useReducedMotion();
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800);
    } catch {
      setCopiedId(null);
    }
  };

  return (
    <section
      id="download"
      className="relative w-full bg-[#0C0C0C] text-[#F5F5F5] pt-20 md:pt-28 pb-6 border-b border-white/8"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 pb-16 md:pb-20">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 pb-10 md:pb-14">
          <div className="md:col-span-8">
            <p className="text-[11px] uppercase tracking-[0.22em] text-[#FF0000] font-medium mb-3">
              Release {RELEASE_TAG} · Python 3.11+ · MIT License
            </p>
            <h2 className="font-serif italic text-[40px] sm:text-[52px] md:text-[64px] tracking-[-0.02em] leading-[1.02] text-white">
              Download{" "}
              <span className="text-[#FF0000]">ContextProof.</span>
            </h2>
          </div>

          <div className="md:col-span-4 flex flex-col justify-end gap-3">
            <p className="text-white/65 text-[15px] leading-relaxed max-w-[400px]">
              Grab the pre-built v{RELEASE_VERSION} wheel, source tarball, or full repository archive
              directly from GitHub Releases.
            </p>
            <div>
              <a
                href={RELEASE_PAGE_URL}
                target="_blank"
                rel="noreferrer"
                className="text-[13px] text-white/80 hover:text-white underline underline-offset-4 decoration-[#FF0000]"
              >
                View {RELEASE_TAG} release notes &amp; SHA-256 on GitHub ↗
              </a>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 md:gap-6">
          {DOWNLOAD_ARTIFACTS.map((item, idx) => (
            <motion.div
              key={item.id}
              initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.55, delay: idx * 0.06 }}
              className="flex flex-col justify-between bg-[#141414] rounded-2xl p-6 ring-1 ring-white/8 hover:ring-white/20 transition-colors gap-6"
            >
              <div className="space-y-3">
                <span className="inline-block text-[10px] uppercase tracking-[0.2em] text-[#FF0000] font-medium">
                  {item.badge}
                </span>
                <h3 className="text-white text-[20px] font-semibold tracking-[-0.01em]">
                  {item.title}
                </h3>
                <p className="text-white/55 text-[13px] leading-relaxed">
                  {item.description}
                </p>
                <div className="bg-[#0a0a0a] rounded-xl ring-1 ring-white/8 px-3.5 py-2.5 text-[11px] font-mono text-white/85 break-all">
                  {item.command}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <a
                  href={item.href}
                  download={item.filename}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 bg-[#FF0000] hover:bg-[#ff2626] text-white text-[13px] font-medium px-4 py-2.5 rounded-full transition-colors"
                >
                  <span>{item.buttonLabel} ↓</span>
                </a>

                <button
                  type="button"
                  onClick={() => void handleCopy(item.id, item.command)}
                  className="inline-flex items-center gap-2 bg-white/8 hover:bg-white/15 text-white text-[13px] font-medium px-4 py-2.5 rounded-full transition-colors cursor-pointer"
                >
                  <span>{copiedId === item.id ? "Copied ✓" : "Copy pip"}</span>
                </button>
              </div>
            </motion.div>
          ))}
        </div>

        <div className="mt-6 bg-[#141414] rounded-2xl ring-1 ring-white/8 px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[13px] text-white/70">
          <div>
            <span className="text-white font-medium mr-2">Run Local Web UI after install:</span>
            <code className="text-white/90 font-mono">contextproof ui</code> opens the loopback
            FastAPI + React workspace without sending telemetry or keys externally.
          </div>
          <a
            href={`${GITHUB_URL}/releases`}
            target="_blank"
            rel="noreferrer"
            className="text-[12px] uppercase tracking-[0.18em] text-[#FF0000] hover:text-white font-medium shrink-0 transition-colors"
          >
            All Releases ↗
          </a>
        </div>
      </div>
    </section>
  );
}
