import { motion, useReducedMotion } from "motion/react";
import { PILLARS, VERDICTS } from "../data/showcaseContent";
import { BranchConnector, HorizontalRule, VerticalConnector } from "./ConnectorLines";

export function WhatIsSection() {
  const reduced = useReducedMotion();

  return (
    <section
      id="what-it-is"
      className="relative w-full bg-[#FF0000] px-6 sm:px-10 py-12 font-manrope overflow-hidden"
    >
      <VerticalConnector heightClass="h-14 sm:h-20" />

      {/* Two-sided split editorial header */}
      <div className="max-w-7xl mx-auto pt-8 pb-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end mb-8">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: -24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
            className="lg:col-span-7 text-left"
          >
            <p className="text-[11px] uppercase tracking-[0.28em] text-white/80 mb-3">
              What ContextProof Is
            </p>
            <h2 className="font-italiana text-4xl sm:text-5xl md:text-6xl text-white leading-[1.08]">
              CI/CD Long-Context Regression Qualification
            </h2>
          </motion.div>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: 24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.65, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="lg:col-span-5 text-left lg:text-right"
          >
            <p className="text-sm sm:text-base text-white/90 font-light leading-relaxed">
              A Python CLI and deterministic evaluation engine that proves whether an LLM
              application still locates, combines, and abstains on evidence before you deploy.
            </p>
          </motion.div>
        </div>

        <HorizontalRule />
      </div>

      <div className="mt-2">
        <BranchConnector />
      </div>

      {/* Three white-connected capability panels */}
      <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-3 border border-white/40 divide-y md:divide-y-0 md:divide-x divide-white/35">
        {PILLARS.map((pillar, idx) => {
          const offsetX = idx === 0 ? -24 : idx === 2 ? 24 : 0;
          const offsetY = idx === 1 ? 20 : 0;
          return (
            <motion.div
              key={pillar.index}
              initial={reduced ? { opacity: 1 } : { opacity: 0, x: offsetX, y: offsetY }}
              whileInView={{ opacity: 1, x: 0, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.6, delay: idx * 0.08, ease: [0.22, 1, 0.36, 1] }}
              className="relative p-7 sm:p-9 text-left"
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
          );
        })}
      </div>

      <VerticalConnector heightClass="h-12 sm:h-16" />

      {/* Four deterministic CI exit codes */}
      <motion.div
        initial={reduced ? { opacity: 1 } : { opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.65 }}
        className="max-w-7xl mx-auto border border-white/40"
      >
        <div className="px-6 py-3 border-b border-white/30 flex flex-wrap items-center justify-between gap-2 text-[11px] uppercase tracking-[0.25em] text-white/85">
          <span>Deterministic Release Gate Verdicts</span>
          <span>Exit Codes 0 – 3</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-white/30">
          {VERDICTS.map((v, i) => (
            <motion.div
              key={v.code}
              initial={reduced ? { opacity: 1 } : { opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.45, delay: i * 0.06 }}
              className="p-6 text-left"
            >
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
            </motion.div>
          ))}
        </div>
      </motion.div>
    </section>
  );
}
