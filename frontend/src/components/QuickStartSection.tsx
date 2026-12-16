import { useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useSpring } from "motion/react";
import { QUICKSTART_STEPS } from "../data/showcaseContent";
import { HorizontalRule, VerticalConnector } from "./ConnectorLines";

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
    stiffness: 120,
    damping: 24,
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
      className="relative w-full bg-[#FF0000] px-6 sm:px-10 py-12 font-manrope overflow-hidden"
    >
      <VerticalConnector heightClass="h-14 sm:h-20" />

      {/* Two-sided Quick Start Header */}
      <div className="max-w-7xl mx-auto pt-8 pb-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end mb-8">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: -24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6 }}
            className="lg:col-span-6 text-left"
          >
            <p className="text-[11px] uppercase tracking-[0.28em] text-white/80 mb-3">
              How To Use
            </p>
            <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white leading-[1.08]">
              Quick Start in Four Steps
            </h2>
          </motion.div>
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: 24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.6, delay: 0.08 }}
            className="lg:col-span-6 text-left lg:text-right"
          >
            <p className="text-sm sm:text-base text-white/90 font-light max-w-xl lg:ml-auto leading-relaxed">
              Install locally or wire directly into GitHub Actions. Every step below connects
              from left to right down the evaluation spine.
            </p>
          </motion.div>
        </div>
        <HorizontalRule />
      </div>

      {/* Alternating Two-Sided Spine Timeline */}
      <div ref={timelineRef} className="max-w-7xl mx-auto relative py-6 space-y-10 lg:space-y-14">
        {/* Scroll-driven center white spine on desktop */}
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

          const commandCard = (
            <motion.div
              initial={reduced ? { opacity: 1 } : { opacity: 0, x: isLeft ? -32 : 32 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
              className="relative border border-white/45 bg-[#FF0000] p-6 text-left"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
                <div className="flex items-baseline gap-3">
                  <span className="text-xs font-mono tracking-[0.22em] text-white/75">
                    {item.step}
                  </span>
                  <h3 className="font-italiana text-2xl sm:text-3xl text-white">
                    {item.title}
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => void handleCopy(item.step, item.command)}
                  className="border border-white/60 px-3 py-1 text-[11px] uppercase tracking-[0.2em] text-white hover:bg-white hover:text-[#FF0000] transition-colors cursor-pointer"
                >
                  {copiedStep === item.step ? "Copied" : "Copy"}
                </button>
              </div>
              <p className="text-xs sm:text-sm text-white/85 font-light mb-4">
                {item.summary}
              </p>
              <pre className="border border-white/30 bg-black/15 p-4 text-xs font-mono text-white overflow-x-auto leading-relaxed">
                <code>{item.command}</code>
              </pre>
            </motion.div>
          );

          const noteCard = (
            <motion.div
              initial={reduced ? { opacity: 1 } : { opacity: 0, x: isLeft ? 32 : -32 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.6, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
              className={`hidden lg:flex flex-col justify-center ${
                isLeft ? "items-start text-left pl-10" : "items-end text-right pr-10"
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
              {/* Center node dot + horizontal branch to card */}
              <span
                aria-hidden="true"
                className="hidden lg:block absolute left-1/2 -translate-x-1/2 top-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full bg-white z-10"
              />
              <span
                aria-hidden="true"
                className={`hidden lg:block absolute top-1/2 -translate-y-1/2 w-10 h-px bg-white/50 ${
                  isLeft ? "right-1/2" : "left-1/2"
                }`}
              />

              {isLeft ? (
                <>
                  <div>{commandCard}</div>
                  <div>{noteCard}</div>
                </>
              ) : (
                <>
                  <div className="order-2 lg:order-1">{noteCard}</div>
                  <div className="order-1 lg:order-2">{commandCard}</div>
                </>
              )}
            </div>
          );
        })}
      </div>

      {/* Full-width Path Resolution Callout */}
      <motion.div
        initial={reduced ? { opacity: 1 } : { opacity: 0, y: 14 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.5 }}
        className="max-w-7xl mx-auto mt-10 border border-white/35 p-5 sm:p-6 text-xs sm:text-sm text-white/90 font-light leading-relaxed flex flex-col md:flex-row md:items-center justify-between gap-4"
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
