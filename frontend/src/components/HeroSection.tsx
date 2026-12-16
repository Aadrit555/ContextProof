import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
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
  const sectionRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start start", "end start"],
  });

  const leftParallax = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [0, 28]);
  const artParallax = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [0, -42]);

  const fadeSlide = (fromX: number, delay: number) => ({
    initial: reduced ? { opacity: 1, x: 0, y: 0 } : { opacity: 0, x: fromX, y: 12 },
    animate: {
      opacity: 1,
      x: 0,
      y: 0,
      transition: reduced
        ? { duration: 0 }
        : { duration: 0.75, delay, ease: [0.22, 1, 0.36, 1] as const },
    },
  });

  return (
    <section
      ref={sectionRef}
      id="overview"
      className="relative w-full min-h-[calc(100vh-4rem)] bg-[#FF0000] flex items-center py-14 sm:py-20 px-6 sm:px-10 font-manrope overflow-hidden"
    >
      <div className="max-w-7xl mx-auto w-full relative">
        {/* Center vertical white spine on desktop */}
        <div
          aria-hidden="true"
          className="hidden lg:flex flex-col items-center justify-between absolute left-1/2 -translate-x-1/2 top-0 bottom-0 w-4 z-20 pointer-events-none"
        >
          <span className="w-2 h-2 rounded-full bg-white" />
          <div className="w-px flex-1 bg-white/40" />
          <span className="w-2 h-2 rounded-full bg-white" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-center">
          {/* Left Side: Brand Identity, Signature, Mission & Copy */}
          <motion.div
            style={{ y: leftParallax }}
            className="lg:col-span-6 relative flex flex-col items-center lg:items-start text-center lg:text-left lg:pr-10"
          >
            {/* Horizontal connecting hairline from left content to center spine */}
            <span
              aria-hidden="true"
              className="hidden lg:block absolute top-1/2 -right-8 w-16 h-px bg-white/45"
            />

            <motion.div {...fadeSlide(-20, 0)} className="mb-8">
              <ContextProofMark />
            </motion.div>

            <motion.p
              {...fadeSlide(-20, 0.1)}
              className="text-white text-[15px] sm:text-[16px] w-full max-w-[430px] leading-[1.6] mb-7 uppercase tracking-wider"
            >
              {HERO_COPY.mission}
            </motion.p>

            <motion.div
              {...fadeSlide(-20, 0.2)}
              className="font-marck text-white text-[64px] sm:text-[92px] xl:text-[116px] leading-none mb-7 select-none"
            >
              {HERO_COPY.signature}
            </motion.div>

            <motion.div
              {...fadeSlide(-20, 0.3)}
              className="text-white leading-[1.6] w-full max-w-[430px] space-y-5 font-light text-[15px] sm:text-[16px]"
            >
              <p>{HERO_COPY.paragraphs[0]}</p>
              <p>{HERO_COPY.paragraphs[1]}</p>
            </motion.div>
          </motion.div>

          {/* Right Side: Uploaded Classical Painting with White Connecting Frame */}
          <motion.div
            style={{ y: artParallax }}
            {...fadeSlide(24, 0.15)}
            className="lg:col-span-6 relative lg:pl-10"
          >
            {/* Horizontal connecting hairline from center spine to right frame */}
            <span
              aria-hidden="true"
              className="hidden lg:block absolute top-1/2 -left-8 w-18 h-px bg-white/45"
            />

            <div className="relative border border-white/40 p-4 sm:p-7">
              <span className="absolute -top-1 -left-1 w-2 h-2 bg-white rounded-full" />
              <span className="absolute -top-1 -right-1 w-2 h-2 bg-white rounded-full" />
              <span className="absolute -bottom-1 -left-1 w-2 h-2 bg-white rounded-full" />
              <span className="absolute -bottom-1 -right-1 w-2 h-2 bg-white rounded-full" />

              <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.24em] text-white/75 pb-3 mb-3 border-b border-white/25">
                <span>Long-Context Evaluation Harness</span>
                <span>v0.1.1 · Open Source</span>
              </div>

              <img
                src={heroPainting}
                alt="Classical figures gathered around a laptop and mobile screens"
                className="w-full h-auto max-h-[470px] object-contain mx-auto block select-none"
              />

              <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.24em] text-white/75 pt-3 mt-3 border-t border-white/25">
                <span>Deterministic Contracts</span>
                <span>0 / 1 / 2 / 3 CI Gate</span>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
