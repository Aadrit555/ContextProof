import { useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useSpring } from "motion/react";
import { QUICKSTART_STEPS } from "../data/showcaseContent";
import { CrossStageConnector, HorizontalConnector } from "./ConnectorLines";

const STEP_NOTES: Record<string, { tag: string; detail: string }> = {
  "01": {
    tag: "Python 3.11+ CLI",
    detail: "Single wheel install with Typer CLI, Pydantic v2 validation, and SQLite run ledger.",
  },
  "02": {
    tag: "Zero Inference Spend",
    detail: "Preflight computes raw, safety-margin, and effective token budgets before any request.",
  },
  "03": {
    tag: "Real Endpoints Only",
    detail: "Supports OpenAI-compatible readers, HTTP app adapters, and RoPE vs. YaRN profiles.",
  },
  "04": {
    tag: "Atomic Recovery",
    detail: "Skips completed variants, increments attempt history, and deduplicates results.jsonl.",
  },
};

export function QuickStartSection() {
  const reduced = useReducedMotion();
  const [copiedStep, setCopiedStep] = useState<string | null>(null);
  const timelineRef = useRef<HTMLDivElement | null>(null);

  const { scrollYProgress } = useScroll({
    target: timelineRef,
    offset: ["start 80%", "end 70%"],
  });
  const spineScale = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 22,
  });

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
      className="relative w-full bg-[#FF0000] px-6 sm:px-12 py-14 font-manrope overflow-hidden"
    >
      <CrossStageConnector direction="left-to-right" />

      {/* Split Editorial Heading */}
      <div className="max-w-7xl mx-auto pt-10 pb-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end mb-8">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: -28 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.65 }}
            className="lg:col-span-6 text-left"
          >
            <p className="text-[11px] uppercase tracking-[0.28em] text-white/75 mb-3">
              How To Use
            </p>
            <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white leading-[1.06]">
              Quick Start in Four Steps
            </h2>
          </motion.div>
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: 28 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.65, delay: 0.08 }}
            className="lg:col-span-6 text-left lg:text-right"
          >
            <p className="text-sm sm:text-base text-white/90 font-light max-w-xl lg:ml-auto leading-relaxed">
              Install locally or wire into GitHub Actions. No hosted control plane, no
              LLM-judge gate, and no hidden token approximations.
            </p>
          </motion.div>
        </div>
        <HorizontalConnector />
      </div>

      {/* Alternating Two-Sided Scroll Spine */}
      <div ref={timelineRef} className="max-w-7xl mx-auto relative py-8 space-y-12 lg:space-y-16">
        <div
          aria-hidden="true"
          className="hidden lg:block absolute left-1/2 -translate-x-1/2 top-0 bottom-0 w-px bg-white/20"
        >
          <motion.div
            style={{ scaleY: reduced ? 1 : spineScale, originY: 0 }}
            className="w-px h-full bg-white"
          />
        </div>

        {QUICKSTART_STEPS.map((item, idx) => {
          const isLeft = idx % 2 === 0;
          const note = STEP_NOTES[item.step];

          const commandBlock = (
            <motion.div
              initial={reduced ? { opacity: 1 } : { opacity: 0, x: isLeft ? -36 : 36 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
              className={`relative border-t border-white/40 pt-5 text-left ${
                isLeft ? "lg:pr-6" : "lg:pl-6"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
                <div className="flex items-baseline gap-3">
                  <span className="text-xs font-mono tracking-[0.22em] text-white/75">
                    {item.step}
                  </span>
                  <h3 className="font-italiana text-3xl text-white">{item.title}</h3>
                </div>
                <button
                  type="button"
                  onClick={() => void handleCopy(item.step, item.command)}
                  className="text-[11px] uppercase tracking-[0.22em] text-white/85 hover:text-white border-b border-white/50 pb-0.5 cursor-pointer"
                >
                  {copiedStep === item.step ? "Copied ✓" : "Copy"}
                </button>
              </div>
              <p className="text-xs sm:text-sm text-white/85 font-light mb-4">
                {item.summary}
              </p>
              <pre className="border-l border-white/55 pl-4 py-1 text-xs font-mono text-white/95 overflow-x-auto leading-relaxed">
                <code>{item.command}</code>
              </pre>
            </motion.div>
          );

          const noteBlock = (
            <motion.div
              initial={reduced ? { opacity: 1 } : { opacity: 0, x: isLeft ? 36 : -36 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.65, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
              className={`hidden lg:flex flex-col justify-center ${
                isLeft ? "items-start text-left pl-12" : "items-end text-right pr-12"
              }`}
            >
              <span className="text-[11px] uppercase tracking-[0.25em] text-white/75 mb-2">
                {note.tag}
              </span>
              <p className="text-sm text-white/90 font-light max-w-sm leading-relaxed">
                {note.detail}
              </p>
            </motion.div>
          );

          return (
            <div
              key={item.step}
              className="relative grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-20 items-center"
            >
              <span
                aria-hidden="true"
                className="hidden lg:block absolute left-1/2 -translate-x-1/2 top-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full bg-white z-10"
              />
              <span
                aria-hidden="true"
                className={`hidden lg:block absolute top-1/2 -translate-y-1/2 w-12 h-px bg-white/55 ${
                  isLeft ? "right-1/2" : "left-1/2"
                }`}
              />

              {isLeft ? (
                <>
                  <div>{commandBlock}</div>
                  <div>{noteBlock}</div>
                </>
              ) : (
                <>
                  <div className="order-2 lg:order-1">{noteBlock}</div>
                  <div className="order-1 lg:order-2">{commandBlock}</div>
                </>
              )}
            </div>
          );
        })}
      </div>

      {/* Minimal Path Resolution Line */}
      <motion.div
        initial={reduced ? { opacity: 1 } : { opacity: 0, y: 14 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.5 }}
        className="max-w-7xl mx-auto mt-10 pt-5 border-t border-white/30 text-xs sm:text-sm text-white/90 font-light leading-relaxed flex flex-col md:flex-row md:items-center justify-between gap-4"
      >
        <div>
          <strong className="uppercase tracking-[0.18em] font-semibold mr-2">
            Path Resolution:
          </strong>
          All relative paths inside a config YAML resolve relative to the config file&apos;s
          directory—for example, <code className="font-mono">../baselines/main.json</code> in{" "}
          <code className="font-mono">examples/contextproof.yaml</code> resolves to{" "}
          <code className="font-mono">baselines/main.json</code>.
        </div>
        <span className="text-[11px] font-mono uppercase tracking-[0.2em] text-white/75 shrink-0">
          Config-Relative Base
        </span>
      </motion.div>
    </section>
  );
}
