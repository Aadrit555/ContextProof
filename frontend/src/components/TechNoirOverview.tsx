import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import type { NavSection } from "../types/api";

const VIDEO_URL =
  "https://res.cloudinary.com/daklr2whx/video/upload/v1778602552/track-video_2_s9lp53.mp4";

const NAV_ITEMS: { id: NavSection; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "runs", label: "Runs" },
  { id: "suites", label: "Suites" },
  { id: "baselines", label: "Baselines" },
  { id: "targets", label: "Targets" },
  { id: "settings", label: "Settings" },
];

export interface TechNoirOverviewProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  apiOnline: boolean | null;
}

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
      {/* Left & right context window brackets */}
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
      {/* Central evidence prism */}
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M40 18L56 40L40 62L24 40L40 18ZM40 31.5L33.5 40L40 48.5L46.5 40L40 31.5Z"
        fill="white"
      />
    </svg>
  );
}

export function TechNoirOverview({
  activeSection,
  onSelectSection,
  apiOnline,
}: TechNoirOverviewProps) {
  const prefersReducedMotion = useReducedMotion();
  const [videoFailed, setVideoFailed] = useState(false);

  const fadeUp = {
    hidden: prefersReducedMotion ? { opacity: 1, y: 0 } : { opacity: 0, y: 18 },
    visible: (delay: number) => ({
      opacity: 1,
      y: 0,
      transition: prefersReducedMotion
        ? { duration: 0 }
        : { duration: 0.75, delay, ease: [0.22, 1, 0.36, 1] as const },
    }),
  };

  return (
    <section
      id="overview"
      className="relative min-h-screen w-full bg-[#FF0000] flex flex-col z-10 font-manrope"
    >
      {/* Minimal horizontal navigation */}
      <header className="absolute top-0 inset-x-0 z-30 px-5 sm:px-10 py-5 flex flex-wrap items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onSelectSection("overview")}
          className="text-white/95 hover:text-white text-xs uppercase tracking-[0.26em] font-semibold cursor-pointer"
        >
          ContextProof
        </button>

        <nav
          aria-label="Primary navigation"
          className="flex flex-wrap items-center gap-x-5 sm:gap-x-7 gap-y-2"
        >
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                className={`relative py-1 text-xs uppercase tracking-[0.2em] transition-opacity cursor-pointer ${
                  isActive
                    ? "text-white font-semibold opacity-100"
                    : "text-white/75 hover:text-white opacity-85 hover:opacity-100"
                }`}
              >
                {item.label}
                {isActive && (
                  <motion.span
                    layoutId="nav-underline"
                    className="absolute left-0 right-0 -bottom-0.5 h-[1px] bg-white"
                    transition={{ duration: 0.25 }}
                  />
                )}
              </button>
            );
          })}
        </nav>

        <div className="hidden lg:flex items-center gap-2 text-[11px] uppercase tracking-[0.18em] text-white/80">
          <span
            className={`inline-block w-1.5 h-1.5 rounded-full ${
              apiOnline === true
                ? "bg-white"
                : apiOnline === false
                  ? "bg-white/35"
                  : "bg-white/60"
            }`}
          />
          <span>
            {apiOnline === true
              ? "Engine Connected"
              : apiOnline === false
                ? "Engine Offline"
                : "Checking Engine"}
          </span>
        </div>
      </header>

      {/* Outer wrapper */}
      <div className="flex-1 flex flex-col items-center w-full pt-[100px] md:pt-[400px]">
        {/* Inner container */}
        <div className="flex flex-col items-center w-full px-8 text-center z-20 relative max-w-[900px] h-auto md:h-[620px] mx-auto">
          <motion.div
            className="mb-12"
            variants={fadeUp}
            initial="hidden"
            animate="visible"
            custom={0}
          >
            <ContextProofMark />
          </motion.div>

          <motion.p
            className="text-white text-[16px] min-h-[100px] w-full max-w-[400px] leading-[1.6] mb-[40px] uppercase tracking-wider mx-auto"
            variants={fadeUp}
            initial="hidden"
            animate="visible"
            custom={0.12}
          >
            WE BUILT CONTEXTPROOF TO EXPOSE WHAT HAPPENS WHEN MODELS ARE ASKED TO REMEMBER MORE THAN THEY CAN RELIABLY HANDLE.
          </motion.p>

          <motion.div
            className="font-marck text-white text-[64px] sm:text-[96px] md:text-[120px] leading-none mb-[32px] select-none"
            variants={fadeUp}
            initial="hidden"
            animate="visible"
            custom={0.22}
          >
            ContextProof
          </motion.div>

          <motion.div
            className="text-white leading-[1.6] mb-[100px] md:mb-24 w-full flex flex-col items-center font-light"
            variants={fadeUp}
            initial="hidden"
            animate="visible"
            custom={0.32}
          >
            <p className="mb-[24px] text-[16px] w-[400px] max-w-full text-center">
              Long Context Does Not Guarantee Reliable Answers. Evidence Can Get Lost, Responses Can Drift, And Models Can Confidently Answer Questions They Should Have Refused.
            </p>
            <p className="text-[16px] w-[400px] max-w-full text-center">
              We Put Every Variant Under Pressure. Test, Compare, Diagnose, And Know Exactly When A Model Is No Longer Meeting Its Contract.
            </p>
          </motion.div>
        </div>
      </div>

      {/* Bottom Cinematic Video with Red Gradient Blend */}
      <div className="relative w-full shrink-0">
        <div className="absolute top-0 left-0 w-full h-[100px] bg-gradient-to-b from-[#FF0000] to-transparent z-10 pointer-events-none" />
        {videoFailed || prefersReducedMotion ? (
          <div className="w-full h-[260px] sm:h-[360px] bg-gradient-to-b from-[#FF0000] via-[#450000] to-[#0A0A0A] flex items-end justify-between px-8 pb-6 text-white/75 text-xs uppercase tracking-[0.2em]">
            <span>
              {prefersReducedMotion
                ? "Reduced motion active — video autoplay paused"
                : "Static visual fallback — video stream unavailable"}
            </span>
            <button
              type="button"
              onClick={() => onSelectSection("runs")}
              className="border border-white/40 px-4 py-1.5 text-white hover:bg-white hover:text-black transition-colors cursor-pointer"
            >
              Open Workspace
            </button>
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
