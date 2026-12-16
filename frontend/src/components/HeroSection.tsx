import { motion, useReducedMotion } from "motion/react";
import heroPainting from "../assets/hero-painting.png";
import { HERO_COPY } from "../data/showcaseContent";
import { VerticalConnector } from "./ConnectorLines";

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

  const fadeUp = {
    hidden: reduced ? { opacity: 1, y: 0 } : { opacity: 0, y: 20 },
    visible: (delay: number) => ({
      opacity: 1,
      y: 0,
      transition: reduced
        ? { duration: 0 }
        : { duration: 0.75, delay, ease: [0.22, 1, 0.36, 1] as const },
    }),
  };

  return (
    <section
      id="overview"
      className="relative w-full bg-[#FF0000] flex flex-col items-center pt-16 sm:pt-24 pb-8 px-6 sm:px-8 text-center font-manrope overflow-hidden"
    >
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        custom={0}
      >
        <ContextProofMark />
      </motion.div>

      <VerticalConnector heightClass="h-12 sm:h-16 my-4" />

      {/* Classical painting with connecting white architectural lines */}
      <motion.div
        variants={fadeUp}
        initial="hidden"
        animate="visible"
        custom={0.12}
        className="relative w-full max-w-[780px] mx-auto border border-white/35 p-4 sm:p-8"
      >
        {/* White corner node markers */}
        <span className="absolute -top-1 -left-1 w-2 h-2 bg-white rounded-full" />
        <span className="absolute -top-1 -right-1 w-2 h-2 bg-white rounded-full" />
        <span className="absolute -bottom-1 -left-1 w-2 h-2 bg-white rounded-full" />
        <span className="absolute -bottom-1 -right-1 w-2 h-2 bg-white rounded-full" />

        {/* Horizontal side-connecting hairlines on wider screens */}
        <span
          aria-hidden="true"
          className="hidden md:block absolute top-1/2 -left-20 w-20 h-px bg-white/40"
        />
        <span
          aria-hidden="true"
          className="hidden md:block absolute top-1/2 -right-20 w-20 h-px bg-white/40"
        />

        <img
          src={heroPainting}
          alt="Classical figures gathered around a laptop and mobile screens"
          className="w-full h-auto max-h-[440px] object-contain mx-auto block select-none"
        />
      </motion.div>

      <VerticalConnector heightClass="h-14 sm:h-20 my-4" />

      <div className="flex flex-col items-center w-full max-w-[900px] mx-auto z-20 relative">
        <motion.p
          variants={fadeUp}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          custom={0.05}
          className="text-white text-[16px] w-full max-w-[400px] leading-[1.6] mb-[40px] uppercase tracking-wider mx-auto"
        >
          {HERO_COPY.mission}
        </motion.p>

        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          custom={0.15}
          className="font-marck text-white text-[64px] sm:text-[96px] md:text-[120px] leading-none mb-[32px] select-none"
        >
          {HERO_COPY.signature}
        </motion.div>

        <motion.div
          variants={fadeUp}
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          custom={0.25}
          className="text-white leading-[1.6] w-full flex flex-col items-center font-light"
        >
          <p className="mb-[24px] text-[16px] w-[400px] max-w-full text-center">
            {HERO_COPY.paragraphs[0]}
          </p>
          <p className="text-[16px] w-[400px] max-w-full text-center">
            {HERO_COPY.paragraphs[1]}
          </p>
        </motion.div>
      </div>
    </section>
  );
}
