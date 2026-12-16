import { motion } from "motion/react";
import { PILLARS, VERDICTS } from "../data/showcaseContent";
import { BranchConnector, VerticalConnector } from "./ConnectorLines";

export function WhatIsSection() {
  return (
    <section
      id="what-it-is"
      className="relative w-full bg-[#FF0000] px-6 sm:px-10 py-10 font-manrope"
    >
      <VerticalConnector heightClass="h-16 sm:h-20" />

      <div className="max-w-5xl mx-auto text-center pt-6">
        <p className="text-[11px] uppercase tracking-[0.28em] text-white/80 mb-3">
          What ContextProof Is
        </p>
        <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white mb-4">
          CI/CD Long-Context Regression Qualification
        </h2>
        <p className="text-sm sm:text-base text-white/90 font-light max-w-xl mx-auto leading-relaxed">
          A Python CLI and deterministic evaluation engine that proves whether an LLM
          application still locates, combines, and abstains on evidence before you deploy.
        </p>
      </div>

      <div className="mt-6">
        <BranchConnector />
      </div>

      {/* Three white-connected capability panels */}
      <div className="max-w-5xl mx-auto grid grid-cols-1 md:grid-cols-3 border border-white/40 divide-y md:divide-y-0 md:divide-x divide-white/35">
        {PILLARS.map((pillar, idx) => (
          <motion.div
            key={pillar.index}
            initial={{ opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.55, delay: idx * 0.08 }}
            className="relative p-7 sm:p-8 text-left"
          >
            <span className="inline-block text-xs font-mono tracking-[0.25em] text-white/75 mb-3">
              {pillar.index}
            </span>
            <h3 className="font-italiana text-2xl sm:text-3xl text-white mb-3">
              {pillar.title}
            </h3>
            <p className="text-sm text-white/90 font-light leading-relaxed">
              {pillar.body}
            </p>
          </motion.div>
        ))}
      </div>

      <VerticalConnector heightClass="h-12 sm:h-16" />

      {/* Four deterministic CI exit codes */}
      <div className="max-w-5xl mx-auto border border-white/40">
        <div className="px-6 py-3 border-b border-white/30 flex items-center justify-between text-[11px] uppercase tracking-[0.25em] text-white/85">
          <span>Deterministic Release Gate Verdicts</span>
          <span>Exit Codes 0 – 3</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-white/30">
          {VERDICTS.map((v) => (
            <div key={v.code} className="p-6 text-left">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-semibold tracking-[0.2em] text-white">
                  {v.label}
                </span>
                <span className="text-xs font-mono border border-white/60 px-2 py-0.5 text-white">
                  exit {v.code}
                </span>
              </div>
              <p className="text-xs text-white/85 font-light leading-relaxed">
                {v.detail}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
