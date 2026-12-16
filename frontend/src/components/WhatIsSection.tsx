import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { HERO_COPY, PILLARS, VERDICTS } from "../data/showcaseContent";
import { CrossStageConnector, HorizontalConnector } from "./ConnectorLines";

const VIDEO_URL =
  "https://res.cloudinary.com/daklr2whx/video/upload/v1778602552/track-video_2_s9lp53.mp4";

function ContextProofMark() {
  return (
    <svg
      width="80"
      height="80"
      viewBox="0 0 80 80"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="ContextProof geometric mark"
    >
      <path
        d="M28 8H12C9.79086 8 8 9.79086 8 12V68C8 70.2091 9.79086 72 12 72H28"
        stroke="white"
        strokeWidth="6"
        strokeLinecap="square"
      />
      <path
        d="M52 8H68C70.2091 8 72 9.79086 72 12V68C72 70.2091 70.2091 72 68 72H52"
        stroke="white"
        strokeWidth="6"
        strokeLinecap="square"
      />
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M40 18L56 40L40 62L24 40L40 18ZM40 31.5L33.5 40L40 48.5L46.5 40L40 31.5Z"
        fill="white"
      />
    </svg>
  );
}

export function WhatIsSection() {
  const reduced = useReducedMotion();
  const [videoFailed, setVideoFailed] = useState(false);

  return (
    <section
      id="what-it-is"
      className="relative w-full bg-[#FF0000] text-white font-manrope overflow-hidden"
    >
      {/* Simple Red Brand Statement Area with Handwritten Signature */}
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 pt-20 md:pt-28 pb-12">
        <div className="flex flex-col items-center text-center max-w-[900px] mx-auto">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.65 }}
            className="mb-10"
          >
            <ContextProofMark />
          </motion.div>

          <motion.p
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.65, delay: 0.08 }}
            className="text-white text-[16px] w-full max-w-[420px] leading-[1.6] mb-8 uppercase tracking-wider mx-auto"
          >
            {HERO_COPY.mission}
          </motion.p>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.65, delay: 0.16 }}
            className="font-marck text-white text-[68px] sm:text-[96px] md:text-[120px] leading-none mb-8 select-none"
          >
            {HERO_COPY.signature}
          </motion.div>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 16 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.3 }}
            transition={{ duration: 0.65, delay: 0.24 }}
            className="text-white leading-[1.6] w-full max-w-[420px] space-y-6 font-light text-[16px]"
          >
            <p>{HERO_COPY.paragraphs[0]}</p>
            <p>{HERO_COPY.paragraphs[1]}</p>
          </motion.div>
        </div>

        <CrossStageConnector direction="left-to-right" />

        {/* Three White-Connected Capabilities */}
        <div className="max-w-6xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-10 md:gap-0 md:divide-x divide-white/30 py-8">
          {PILLARS.map((pillar, idx) => (
            <motion.div
              key={pillar.index}
              initial={reduced ? { opacity: 1 } : { opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.6, delay: idx * 0.08 }}
              className="md:px-8 first:md:pl-0 last:md:pr-0 text-left"
            >
              <div className="flex items-center gap-3 mb-3">
                <span className="w-1.5 h-1.5 rounded-full bg-white" />
                <span className="text-xs font-mono tracking-[0.25em] text-white/75">
                  {pillar.index}
                </span>
              </div>
              <h3 className="font-serif italic text-3xl sm:text-4xl text-white mb-2">
                {pillar.title}
              </h3>
              <p className="text-sm text-white/90 font-light leading-relaxed">
                {pillar.body}
              </p>
            </motion.div>
          ))}
        </div>

        <HorizontalConnector className="max-w-6xl mx-auto my-6" />

        {/* Four Exit Codes */}
        <div className="max-w-6xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 py-6">
          {VERDICTS.map((v) => (
            <div key={v.code} className="border-l border-white/45 pl-5 text-left">
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-sm font-semibold tracking-[0.2em] text-white">
                  {v.label}
                </span>
                <span className="text-xs font-mono text-white/80">exit {v.code}</span>
              </div>
              <p className="text-xs sm:text-sm text-white/85 font-light leading-relaxed">
                {v.detail}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Bottom Cinematic Video with 100px #FF0000 Gradient Blend */}
      <div className="relative w-full shrink-0 mt-6">
        <div className="absolute top-0 left-0 w-full h-[100px] bg-gradient-to-b from-[#FF0000] to-transparent z-10 pointer-events-none" />
        {videoFailed || reduced ? (
          <div className="w-full h-[200px] sm:h-[280px] bg-gradient-to-b from-[#FF0000] via-[#450000] to-[#0C0C0C] flex items-end justify-center pb-6 text-white/70 text-xs uppercase tracking-[0.2em]">
            {reduced
              ? "Reduced motion active — video autoplay paused"
              : "Static fallback — video stream unavailable"}
          </div>
        ) : (
          <video
            autoPlay
            loop
            muted
            playsInline
            onError={() => setVideoFailed(true)}
            className="w-full h-auto block object-contain"
          >
            <source src={VIDEO_URL} type="video/mp4" />
          </video>
        )}
      </div>
    </section>
  );
}
