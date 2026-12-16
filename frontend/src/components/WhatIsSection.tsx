import { motion, useReducedMotion } from "motion/react";
import { PILLARS, VERDICTS } from "../data/showcaseContent";
import { CrossStageConnector, HorizontalConnector } from "./ConnectorLines";

export function WhatIsSection() {
  const reduced = useReducedMotion();

  return (
    <section
      id="what-it-is"
      className="relative w-full bg-[#FF0000] px-6 sm:px-12 py-14 font-manrope overflow-hidden"
    >
      <CrossStageConnector direction="left-to-right" />

      {/* Split Editorial Heading */}
      <div className="max-w-7xl mx-auto pt-10 pb-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end mb-8">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: -28 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
            className="lg:col-span-7 text-left"
          >
            <p className="text-[11px] uppercase tracking-[0.28em] text-white/75 mb-3">
              What ContextProof Is
            </p>
            <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white leading-[1.06]">
              CI/CD Long-Context Regression Qualification
            </h2>
          </motion.div>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: 28 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.7, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="lg:col-span-5 text-left lg:text-right"
          >
            <p className="text-sm sm:text-base text-white/90 font-light leading-relaxed">
              A Python CLI and deterministic evaluation engine that proves whether an LLM
              application still locates, combines, and abstains on evidence before deployment.
            </p>
          </motion.div>
        </div>

        <HorizontalConnector />
      </div>

      {/* Borderless Three-Column Editorial Flow with Hairline Dividers */}
      <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-10 md:gap-0 md:divide-x divide-white/30 py-8">
        {PILLARS.map((pillar, idx) => (
          <motion.div
            key={pillar.index}
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.65, delay: idx * 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="relative md:px-8 first:md:pl-0 last:md:pr-0 text-left"
          >
            <div className="flex items-center gap-3 mb-4">
              <span className="w-1.5 h-1.5 rounded-full bg-white" />
              <span className="text-xs font-mono tracking-[0.25em] text-white/75">
                {pillar.index}
              </span>
            </div>
            <h3 className="font-italiana text-3xl sm:text-4xl text-white mb-3">
              {pillar.title}
            </h3>
            <p className="text-sm sm:text-[15px] text-white/90 font-light leading-[1.65]">
              {pillar.body}
            </p>
          </motion.div>
        ))}
      </div>

      <CrossStageConnector direction="right-to-left" />

      {/* Open Verdict Contract Strip */}
      <div className="max-w-7xl mx-auto pt-8 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] uppercase tracking-[0.25em] text-white/75 pb-4 border-b border-white/25">
          <span>Deterministic Release Gate Verdicts</span>
          <span>Exit Codes 0 – 3</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 pt-6">
          {VERDICTS.map((v, i) => (
            <motion.div
              key={v.code}
              initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5, delay: i * 0.08 }}
              className="border-l border-white/40 pl-5 text-left"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-semibold tracking-[0.22em] text-white">
                  {v.label}
                </span>
                <span className="text-xs font-mono text-white/75">exit {v.code}</span>
              </div>
              <p className="text-xs sm:text-sm text-white/85 font-light leading-relaxed">
                {v.detail}
              </p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
