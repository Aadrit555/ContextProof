import { useRef, useState } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import { GITHUB_URL } from "../data/showcaseContent";
import { VerticalConnector } from "./ConnectorLines";

const VIDEO_URL =
  "https://res.cloudinary.com/daklr2whx/video/upload/v1778602552/track-video_2_s9lp53.mp4";

export function FooterVideoSection() {
  const reduced = useReducedMotion();
  const [videoFailed, setVideoFailed] = useState(false);
  const videoWrapRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: videoWrapRef,
    offset: ["start end", "end end"],
  });
  const videoScale = useTransform(scrollYProgress, [0, 1], reduced ? [1, 1] : [0.96, 1]);

  return (
    <footer className="relative w-full bg-[#FF0000] font-manrope overflow-hidden">
      <VerticalConnector heightClass="h-14 sm:h-20" />

      {/* Two-sided GitHub + Docs strip */}
      <div className="max-w-7xl mx-auto px-6 sm:px-10 pt-6 pb-16">
        <div className="border border-white/40 grid grid-cols-1 lg:grid-cols-12 divide-y lg:divide-y-0 lg:divide-x divide-white/35">
          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: -20 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.55 }}
            className="lg:col-span-7 p-7 sm:p-10 text-left"
          >
            <p className="text-[11px] uppercase tracking-[0.28em] text-white/80 mb-2">
              Open Source · MIT License
            </p>
            <h2 className="font-italiana text-4xl sm:text-5xl text-white mb-3">
              Explore ContextProof on GitHub
            </h2>
            <p className="text-sm text-white/85 font-light max-w-xl leading-relaxed">
              Full Python package, 15-case curated corpus, offline &amp; live GitHub Actions
              workflows, and static HTML/JSON/JUnit reporting.
            </p>
          </motion.div>

          <motion.div
            initial={reduced ? { opacity: 1 } : { opacity: 0, x: 20 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.55, delay: 0.08 }}
            className="lg:col-span-5 p-7 sm:p-10 flex flex-col justify-center gap-3"
          >
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="border border-white bg-white text-[#FF0000] px-6 py-3 text-center text-xs uppercase tracking-[0.24em] font-semibold hover:bg-[#FF0000] hover:text-white transition-colors"
            >
              GitHub · Aadrit555/ContextProof ↗
            </a>
            <div className="grid grid-cols-2 gap-3">
              <a
                href={`${GITHUB_URL}/blob/main/docs/QUICKSTART.md`}
                target="_blank"
                rel="noreferrer"
                className="border border-white/60 text-white px-4 py-2.5 text-center text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-[#FF0000] transition-colors"
              >
                Quickstart
              </a>
              <a
                href={`${GITHUB_URL}/blob/main/docs/CONFIGURATION.md`}
                target="_blank"
                rel="noreferrer"
                className="border border-white/60 text-white px-4 py-2.5 text-center text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-[#FF0000] transition-colors"
              >
                Config Docs
              </a>
            </div>
          </motion.div>
        </div>
      </div>

      {/* Bottom Cinematic Video with Scroll Scale + 100px Red Gradient Blend */}
      <motion.div
        ref={videoWrapRef}
        style={{ scale: videoScale }}
        className="relative w-full shrink-0 origin-bottom"
      >
        <div className="absolute top-0 left-0 w-full h-[100px] bg-gradient-to-b from-[#FF0000] to-transparent z-10 pointer-events-none" />
        {videoFailed || reduced ? (
          <div className="w-full h-[220px] sm:h-[320px] bg-gradient-to-b from-[#FF0000] via-[#450000] to-[#0A0A0A] flex items-end justify-center pb-8 text-white/75 text-xs uppercase tracking-[0.2em]">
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
      </motion.div>
    </footer>
  );
}
