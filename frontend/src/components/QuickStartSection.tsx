import { useState } from "react";
import { motion } from "motion/react";
import { QUICKSTART_STEPS } from "../data/showcaseContent";
import { VerticalConnector } from "./ConnectorLines";

export function QuickStartSection() {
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
      className="relative w-full bg-[#FF0000] px-6 sm:px-10 py-10 font-manrope"
    >
      <VerticalConnector heightClass="h-16 sm:h-20" />

      <div className="max-w-4xl mx-auto text-center pt-6 pb-10">
        <p className="text-[11px] uppercase tracking-[0.28em] text-white/80 mb-3">
          How To Use
        </p>
        <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white mb-4">
          Quick Start in Four Steps
        </h2>
        <p className="text-sm sm:text-base text-white/90 font-light max-w-xl mx-auto leading-relaxed">
          Install locally or wire directly into GitHub Actions. No hosted control plane,
          no LLM judge, and no hidden token approximations.
        </p>
      </div>

      {/* Connected vertical spine timeline */}
      <div className="max-w-4xl mx-auto relative space-y-6">
        <div
          aria-hidden="true"
          className="hidden sm:block absolute left-6 top-6 bottom-6 w-px bg-white/40"
        />

        {QUICKSTART_STEPS.map((item, idx) => (
          <motion.div
            key={item.step}
            initial={{ opacity: 0, y: 14 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.5, delay: idx * 0.06 }}
            className="relative sm:pl-16"
          >
            {/* Spine node dot + horizontal branch */}
            <span
              aria-hidden="true"
              className="hidden sm:block absolute left-[21px] top-8 w-2 h-2 rounded-full bg-white"
            />
            <span
              aria-hidden="true"
              className="hidden sm:block absolute left-6 top-[35px] w-10 h-px bg-white/45"
            />

            <div className="border border-white/45 bg-[#FF0000] p-6">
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
            </div>
          </motion.div>
        ))}

        {/* Path resolution note */}
        <div className="sm:pl-16 pt-2">
          <div className="border border-white/35 p-5 text-xs text-white/90 font-light leading-relaxed">
            <strong className="uppercase tracking-[0.18em] font-semibold mr-2">
              Path Resolution:
            </strong>
            All relative paths inside a config YAML resolve relative to the config file&apos;s
            directory—for example, <code className="font-mono">../baselines/main.json</code> in{" "}
            <code className="font-mono">examples/contextproof.yaml</code> resolves to{" "}
            <code className="font-mono">baselines/main.json</code>.
          </div>
        </div>
      </div>
    </section>
  );
}
