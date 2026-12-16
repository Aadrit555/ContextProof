import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { QUICKSTART_STEPS } from "../data/showcaseContent";

export function QuickStartSection() {
  const reduced = useReducedMotion();
  const [copiedStep, setCopiedStep] = useState<string | null>(null);

  const handleCopy = async (step: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedStep(step);
      setTimeout(() => setCopiedStep((prev) => (prev === step ? null : prev)), 1800);
    } catch {
      setCopiedStep(null);
    }
  };

  return (
    <section
      id="quickstart"
      className="relative w-full bg-[#0C0C0C] text-[#F5F5F5] py-20 md:py-28"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 pb-10 md:pb-14">
          <div className="md:col-span-8">
            <h2 className="font-serif italic text-[40px] sm:text-[52px] md:text-[64px] tracking-[-0.02em] leading-[1.02] text-white">
              Quick Start &amp;{" "}
              <span className="text-[#FF0000]">CLI Workflow.</span>
            </h2>
          </div>
          <div className="md:col-span-4 flex items-end">
            <p className="text-white/65 text-[15px] leading-relaxed max-w-[400px]">
              Copy each command in sequence to install ContextProof, preview token budgets,
              run against your model endpoint, and gate pull requests.
            </p>
          </div>
        </div>

        {/* Cinematic-Lab #141414 Cards Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 md:gap-6">
          {QUICKSTART_STEPS.map((item, idx) => (
            <motion.div
              key={item.step}
              initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.55, delay: idx * 0.06 }}
              className="flex flex-col justify-between bg-[#141414] rounded-2xl overflow-hidden ring-1 ring-white/8 hover:ring-white/15 transition-colors"
            >
              <div className="p-6 pb-4">
                <pre className="bg-[#0a0a0a] rounded-xl ring-1 ring-white/8 p-4 text-xs font-mono text-white/90 overflow-x-auto leading-relaxed">
                  <code>{item.command}</code>
                </pre>
              </div>

              <div className="flex items-center justify-between gap-4 px-6 pb-5 pt-1">
                <div className="min-w-0">
                  <p className="text-white text-[17px] md:text-[18px] font-semibold tracking-[-0.01em] truncate">
                    {item.step} · {item.title}
                  </p>
                  <p className="text-white/50 text-[13px] mt-0.5 line-clamp-2">
                    {item.summary}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => void handleCopy(item.step, item.command)}
                  className="shrink-0 inline-flex items-center gap-2 bg-white/8 hover:bg-white/15 text-white text-[13px] font-medium px-4 py-2.5 rounded-full transition-colors cursor-pointer"
                >
                  <span>{copiedStep === item.step ? "Copied ✓" : "Copy"}</span>
                </button>
              </div>
            </motion.div>
          ))}
        </div>

        {/* Path resolution note card */}
        <div className="mt-6 bg-[#141414] rounded-2xl ring-1 ring-white/8 px-6 py-5 flex flex-col md:flex-row md:items-center justify-between gap-3 text-[13px] text-white/70">
          <div>
            <span className="text-white font-medium mr-2">Path Resolution:</span>
            Relative paths in YAML configs resolve relative to the config file&apos;s
            directory — <code className="text-white/90 font-mono">../baselines/main.json</code>{" "}
            inside <code className="text-white/90 font-mono">examples/contextproof.yaml</code>{" "}
            maps to <code className="text-white/90 font-mono">baselines/main.json</code>.
          </div>
          <span className="text-[11px] uppercase tracking-[0.2em] text-[#FF0000] font-medium shrink-0">
            Config-Relative
          </span>
        </div>
      </div>
    </section>
  );
}
