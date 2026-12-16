import type { ReactNode } from "react";
import { motion } from "motion/react";
import {
  DEFAULT_ABOUT_CONFIG,
  type AboutSectionConfig,
} from "../data/aboutConfig";

export interface TechNoirAboutProps {
  config?: AboutSectionConfig;
  logo?: ReactNode;
}

const fadeUp = {
  hidden: { opacity: 0, y: 20 },
  visible: (delay: number) => ({
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.7,
      delay,
      ease: [0.22, 1, 0.36, 1] as const,
    },
  }),
};

function DefaultLogoMark() {
  return (
    <svg
      width="80"
      height="80"
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="Brand emblem"
    >
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M60 120C26.8629 120 0 93.1371 0 60V0C22.5654 0 42.2213 12.4569 52.4662 30.8691C38.4788 34.2089 28.0787 46.7902 28.0787 61.8006V63.1443C28.0787 79.9648 41.7146 93.6006 58.5353 93.6006H59.8789L59.8785 61.8006C59.8785 79.3633 74.1159 93.6006 91.6787 93.6006L91.6787 61.8006C91.6787 44.2783 77.5071 30.0661 60 30.0008L60 0H62.5352C94.2722 0 120 25.7279 120 57.4648V60C120 93.1371 93.1371 120 60 120Z"
        fill="white"
      />
    </svg>
  );
}

export function TechNoirAbout({
  config = DEFAULT_ABOUT_CONFIG,
  logo,
}: TechNoirAboutProps) {
  return (
    <section className="relative min-h-screen w-full bg-[#FF0000] flex flex-col z-10 font-manrope">
      <div className="flex-1 flex flex-col items-center w-full pt-[100px] md:pt-[400px]">
        <div className="flex flex-col items-center w-full px-8 text-center z-20 relative max-w-[900px] h-auto md:h-[620px] mx-auto">
          <motion.div
            className="mb-12"
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.3 }}
            custom={0}
          >
            {logo ?? <DefaultLogoMark />}
          </motion.div>

          <motion.p
            className="text-white text-[16px] h-[100px] w-full max-w-[400px] leading-[1.6] mb-[40px] uppercase tracking-wider mx-auto"
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.3 }}
            custom={0.12}
          >
            {config.missionStatement}
          </motion.p>

          <motion.div
            className="font-marck text-white text-[120px] leading-none mb-[32px]"
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.3 }}
            custom={0.24}
          >
            {config.signature}
          </motion.div>

          <motion.div
            className="text-white leading-[1.6] mb-[100px] md:mb-24 w-full flex flex-col items-center font-light"
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.3 }}
            custom={0.36}
          >
            <p className="mb-[24px] text-[16px] w-[400px] max-w-full text-center">
              {config.paragraphs[0]}
            </p>
            <p className="text-[16px] w-[400px] max-w-full text-center">
              {config.paragraphs[1]}
            </p>
          </motion.div>
        </div>
      </div>

      <div className="relative w-full shrink-0">
        <div className="absolute top-0 left-0 w-full h-[100px] bg-gradient-to-b from-[#FF0000] to-transparent z-10 pointer-events-none" />
        <video
          autoPlay
          loop
          muted
          playsInline
          className="w-full h-auto block object-contain"
        >
          <source src={config.videoUrl} type="video/mp4" />
        </video>
      </div>
    </section>
  );
}
