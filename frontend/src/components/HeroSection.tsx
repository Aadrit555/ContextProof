import { useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useSpring, useTransform } from "motion/react";
import heroPainting from "../assets/hero-painting.webp";
import {
  GITHUB_URL,
  HERO_SPLITFLAP_WORDS,
  LAST_UPDATED,
  SDIST_DOWNLOAD_PATH,
  SDIST_FILENAME,
  SOURCE_ZIP_DOWNLOAD_PATH,
  SOURCE_ZIP_FILENAME,
  WHEEL_DOWNLOAD_PATH,
  WHEEL_FILENAME,
} from "../data/showcaseContent";
import SplitFlapText from "./SplitFlapText";

export function HeroSection() {
  const reduced = useReducedMotion();
  const [copiedPip, setCopiedPip] = useState(false);
  const stageRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start start", "end end"],
  });

  const smooth = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 24,
    restDelta: 0.001,
  });

  // Painting starts visible cleanly for LCP, then rises softly into lock position on scroll
  const artY = useTransform(smooth, [0, 0.45, 0.85, 1], ["8vh", "0vh", "0vh", "-4vh"]);
  const artOpacity = useTransform(smooth, [0, 0.14, 0.45, 1], [0.95, 1, 1, 1]);
  const artScale = useTransform(smooth, [0, 0.45, 1], [0.97, 1, 1]);
  const lineDraw = useTransform(smooth, [0.08, 0.58], [0, 1]);
  const cueOpacity = useTransform(smooth, [0, 0.18], [0.75, 0]);

  return (
    <section
      ref={stageRef}
      id="overview"
      className={`relative w-full bg-[#FF0000] ${
        reduced ? "min-h-[calc(100vh-4rem)]" : "h-[185vh]"
      }`}
    >
      <div
        className={`${
          reduced
            ? "min-h-[calc(100vh-4rem)]"
            : "sticky top-16 min-h-[calc(100vh-4rem)]"
        } w-full flex flex-col justify-between max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 pt-10 md:pt-14 pb-8 overflow-hidden`}
      >
        {/* Cinematic-Lab 8/4 Split Editorial Header */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 relative z-20">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, ease: [0.22, 1, 0.36, 1] }}
            className="md:col-span-8"
          >
            <h1 className="font-serif italic text-[42px] sm:text-[56px] md:text-[64px] lg:text-[80px] tracking-[-0.02em] leading-[0.98] text-white">
              Long-context evals,
              <br />
              <span className="text-black">without the guesswork.</span>
            </h1>
            <div className="mt-5 inline-flex flex-col items-start gap-2">
              <SplitFlapText
                words={[...HERO_SPLITFLAP_WORDS]}
                intro={false}
                tileColor="#ffffff"
                textColor="#000000"
                fontSize="clamp(16px, 2.4vw, 28px)"
                padTo={12}
                gap={4}
                tileRadius={6}
                flipsPerChar={3}
                cycleDelay={3200}
              />
            </div>
          </motion.div>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="md:col-span-4 flex flex-col justify-end gap-5"
          >
            <p className="text-white/90 text-[15px] md:text-base leading-relaxed max-w-[400px]">
              Python CLI &amp; CI regression gate built to test evidence placement, distractor
              competition, and abstention contracts across real model endpoints.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <a
                href={WHEEL_DOWNLOAD_PATH}
                download={WHEEL_FILENAME}
                className="inline-flex items-center bg-white hover:bg-white/90 text-[#FF0000] text-[13px] font-semibold px-4 py-2 rounded-full transition-colors shadow-sm"
              >
                Download v0.2.0 (.whl) ↓
              </a>
              <a
                href="#scale"
                className="inline-flex items-center bg-black/20 hover:bg-black/30 border border-white/30 text-white text-[13px] font-medium px-4 py-2 rounded-full transition-colors"
              >
                Eval Scale
              </a>
              <a
                href={GITHUB_URL}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center bg-black/20 hover:bg-black/30 border border-white/30 text-white text-[13px] font-medium px-4 py-2 rounded-full transition-colors"
              >
                GitHub ↗
              </a>
            </div>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[11px] font-mono text-white/85">
              <a
                href={SDIST_DOWNLOAD_PATH}
                download={SDIST_FILENAME}
                className="hover:text-white underline underline-offset-4 decoration-white/25"
              >
                .tar.gz
              </a>
              <span>·</span>
              <a
                href={SOURCE_ZIP_DOWNLOAD_PATH}
                download={SOURCE_ZIP_FILENAME}
                className="hover:text-white underline underline-offset-4 decoration-white/25"
              >
                .zip
              </a>
              <span>·</span>
              <a
                href="/api/release"
                target="_blank"
                rel="noreferrer"
                className="hover:text-white underline underline-offset-4 decoration-white/25"
              >
                /api/release
              </a>
              <span>·</span>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(`pip install https://pascal.aadrit.space${WHEEL_DOWNLOAD_PATH}`);
                    setCopiedPip(true);
                    setTimeout(() => setCopiedPip(false), 1600);
                  } catch {
                    setCopiedPip(false);
                  }
                }}
                className="text-white hover:text-black transition-colors cursor-pointer font-semibold"
              >
                {copiedPip ? "pip copied ✓" : "copy pip cmd"}
              </button>
            </div>
          </motion.div>
        </div>

        {/* Scroll-Animated White Connecting Lines + Rising Classical Painting Stage */}
        <div className="relative mt-6 md:mt-8 flex-1 flex items-center justify-center min-h-[280px]">
          <svg
            aria-hidden="true"
            viewBox="0 0 1400 380"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            className="pointer-events-none hidden lg:block absolute inset-0 w-full h-full z-10"
            preserveAspectRatio="none"
          >
            <path
              d="M 60 28 V 190 H 355"
              stroke="rgba(255,255,255,0.22)"
              strokeWidth="1"
            />
            <path
              d="M 1340 28 V 190 H 1045"
              stroke="rgba(255,255,255,0.22)"
              strokeWidth="1"
            />
            <motion.path
              d="M 60 28 V 190 H 355"
              stroke="rgba(255,255,255,0.9)"
              strokeWidth="1.5"
              style={reduced ? undefined : { pathLength: lineDraw }}
            />
            <motion.path
              d="M 1340 28 V 190 H 1045"
              stroke="rgba(255,255,255,0.9)"
              strokeWidth="1.5"
              style={reduced ? undefined : { pathLength: lineDraw }}
            />
            <circle cx="60" cy="28" r="4" fill="white" />
            <circle cx="355" cy="190" r="4" fill="white" />
            <circle cx="1340" cy="28" r="4" fill="white" />
            <circle cx="1045" cy="190" r="4" fill="white" />
          </svg>

          <motion.div
            style={
              reduced
                ? undefined
                : { y: artY, opacity: artOpacity, scale: artScale }
            }
            className="relative z-20 w-full max-w-[820px] flex flex-col items-center"
          >
            <div className="relative w-full flex flex-col items-center">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-10 inset-y-4 rounded-full bg-[radial-gradient(ellipse_at_center,rgba(255,255,255,0.22)_0%,rgba(255,0,0,0)_68%)] blur-2xl"
              />
              <img
                src={heroPainting}
                width={1200}
                height={799}
                fetchPriority="high"
                decoding="async"
                alt="Classical figures gathered around a laptop and mobile screens"
                className="relative w-full h-auto max-h-[34vh] sm:max-h-[42vh] lg:max-h-[460px] object-contain mx-auto block select-none drop-shadow-[0_28px_46px_rgba(0,0,0,0.45)]"
              />
              <div className="mt-2 flex flex-wrap items-center justify-center gap-3 text-[11px] font-mono tracking-[0.2em] uppercase text-white/85">
                <span>ContextProof · v0.2.0</span>
                <span aria-hidden="true">·</span>
                <span>Updated {LAST_UPDATED}</span>
                <span aria-hidden="true">·</span>
                <span>PASS (0) · BLOCK (1) · INCONCLUSIVE (2) · ERROR (3)</span>
              </div>
            </div>
          </motion.div>
        </div>

        {!reduced && (
          <motion.div
            style={{ opacity: cueOpacity }}
            className="pointer-events-none text-center text-[11px] uppercase tracking-[0.26em] text-white/85 pt-2"
          >
            Scroll to reveal ↓
          </motion.div>
        )}
      </div>
    </section>
  );
}
