import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useSpring, useTransform } from "motion/react";
import heroPainting from "../assets/hero-painting.png";
import { HERO_COPY } from "../data/showcaseContent";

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

export function HeroSection() {
  const reduced = useReducedMotion();
  const stageRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start start", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 24,
    restDelta: 0.001,
  });

  // Painting enters from below (45vh -> 0vh), locks into showcase position (0.55..0.85),
  // then subtly lifts upward before the sticky stage pushes off-screen into WhatIsSection.
  const artY = useTransform(smoothProgress, [0, 0.55, 0.85, 1], ["48vh", "0vh", "0vh", "-6vh"]);
  const artOpacity = useTransform(smoothProgress, [0, 0.12, 0.45, 1], [0, 0.35, 1, 1]);
  const artScale = useTransform(smoothProgress, [0, 0.55, 1], [0.92, 1, 1]);
  const connectorPath = useTransform(smoothProgress, [0.1, 0.6], [0, 1]);
  const leftShiftY = useTransform(smoothProgress, [0, 0.6, 1], [0, 0, -18]);
  const cueOpacity = useTransform(smoothProgress, [0, 0.2], [0.85, 0]);

  const reveal = (fromX: number, delay: number) => ({
    initial: reduced ? { opacity: 1, x: 0 } : { opacity: 0, x: fromX },
    animate: {
      opacity: 1,
      x: 0,
      transition: reduced
        ? { duration: 0 }
        : { duration: 0.85, delay, ease: [0.22, 1, 0.36, 1] as const },
    },
  });

  return (
    <section
      ref={stageRef}
      id="overview"
      className={`relative w-full bg-[#FF0000] font-manrope ${
        reduced ? "min-h-[calc(100vh-4rem)]" : "h-[195vh]"
      }`}
    >
      <div
        className={`${
          reduced
            ? "min-h-[calc(100vh-4rem)]"
            : "sticky top-16 h-[calc(100vh-4rem)]"
        } w-full flex items-center py-8 sm:py-14 px-6 sm:px-12 overflow-hidden`}
      >
        {/* Sweeping white vector connecting lines linking left typography & rising painting */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1440 760"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="pointer-events-none hidden lg:block absolute inset-0 w-full h-full z-10"
          preserveAspectRatio="none"
        >
          <motion.path
            d="M 140 110 H 640 V 350"
            stroke="rgba(255,255,255,0.45)"
            strokeWidth="1.25"
            initial={reduced ? { pathLength: 1 } : { pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }}
          />
          <motion.path
            d="M 640 350 V 640 H 220"
            stroke="rgba(255,255,255,0.45)"
            strokeWidth="1.25"
            initial={reduced ? { pathLength: 1 } : { pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 1.2, delay: 0.15, ease: [0.22, 1, 0.36, 1] }}
          />
          {/* Connector branch to painting draws in as painting rises on scroll */}
          <motion.path
            d="M 640 350 H 1240 V 580"
            stroke="rgba(255,255,255,0.75)"
            strokeWidth="1.25"
            style={reduced ? undefined : { pathLength: connectorPath }}
          />
          <circle cx="140" cy="110" r="3.5" fill="white" />
          <circle cx="640" cy="110" r="3" fill="white" />
          <circle cx="640" cy="350" r="4" fill="white" />
          <circle cx="220" cy="640" r="3.5" fill="white" />
        </svg>

        <div className="max-w-7xl mx-auto w-full relative z-20">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-10 items-center">
            {/* Left Side: Mark, Mission, Handwritten Signature, Paragraphs */}
            <motion.div
              style={reduced ? undefined : { y: leftShiftY }}
              className="lg:col-span-5 flex flex-col items-center lg:items-start text-center lg:text-left"
            >
              <motion.div {...reveal(-24, 0)} className="mb-6 sm:mb-10">
                <ContextProofMark />
              </motion.div>

              <motion.p
                {...reveal(-24, 0.1)}
                className="text-white text-[14px] sm:text-[16px] w-full max-w-[400px] leading-[1.6] mb-5 sm:mb-8 uppercase tracking-wider"
              >
                {HERO_COPY.mission}
              </motion.p>

              <motion.div
                {...reveal(-24, 0.2)}
                className="font-marck text-white text-[56px] sm:text-[90px] xl:text-[120px] leading-none mb-5 sm:mb-8 select-none"
              >
                {HERO_COPY.signature}
              </motion.div>

              <motion.div
                {...reveal(-24, 0.3)}
                className="text-white leading-[1.6] w-full max-w-[400px] space-y-4 sm:space-y-6 font-light text-[14px] sm:text-[16px]"
              >
                <p>{HERO_COPY.paragraphs[0]}</p>
                <p>{HERO_COPY.paragraphs[1]}</p>
              </motion.div>
            </motion.div>

            {/* Right Side: Transparent Cutout Classical Painting Rising from Below on Scroll */}
            <motion.div
              style={
                reduced
                  ? undefined
                  : { y: artY, opacity: artOpacity, scale: artScale }
              }
              className="lg:col-span-7 relative flex items-center justify-center"
            >
              <span
                aria-hidden="true"
                className="hidden sm:block absolute -top-4 -left-2 w-8 h-8 border-t border-l border-white/60"
              />
              <span
                aria-hidden="true"
                className="hidden sm:block absolute -bottom-4 -right-2 w-8 h-8 border-b border-r border-white/60"
              />

              <img
                src={heroPainting}
                alt="Classical figures gathered around a laptop and mobile screens"
                className="w-full h-auto max-h-[28vh] sm:max-h-[36vh] lg:max-h-[560px] object-contain block select-none drop-shadow-[0_24px_40px_rgba(0,0,0,0.28)]"
              />
            </motion.div>
          </div>
        </div>

        {/* Subtle scroll cue at bottom of stage before painting rises */}
        {!reduced && (
          <motion.div
            style={{ opacity: cueOpacity }}
            className="pointer-events-none absolute bottom-5 left-1/2 -translate-x-1/2 text-[10px] uppercase tracking-[0.28em] text-white/80"
          >
            Scroll ↓
          </motion.div>
        )}
      </div>
    </section>
  );
}
