import { useState } from "react";
import { useReducedMotion } from "motion/react";
import { GITHUB_URL } from "../data/showcaseContent";
import { VerticalConnector } from "./ConnectorLines";

const VIDEO_URL =
  "https://res.cloudinary.com/daklr2whx/video/upload/v1778602552/track-video_2_s9lp53.mp4";

export function FooterVideoSection() {
  const reduced = useReducedMotion();
  const [videoFailed, setVideoFailed] = useState(false);

  return (
    <footer className="relative w-full bg-[#FF0000] font-manrope">
      <VerticalConnector heightClass="h-16 sm:h-20" />

      <div className="max-w-4xl mx-auto px-6 sm:px-10 pt-6 pb-16 text-center space-y-6">
        <p className="text-[11px] uppercase tracking-[0.28em] text-white/80">
          Open Source · MIT License
        </p>
        <h2 className="font-italiana text-4xl sm:text-5xl text-white">
          Explore the Repository
        </h2>
        <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="border border-white bg-white text-[#FF0000] px-7 py-3 text-xs uppercase tracking-[0.24em] font-semibold hover:bg-[#FF0000] hover:text-white transition-colors"
          >
            GitHub · Aadrit555/ContextProof ↗
          </a>
          <a
            href={`${GITHUB_URL}/blob/main/docs/QUICKSTART.md`}
            target="_blank"
            rel="noreferrer"
            className="border border-white/60 text-white px-6 py-3 text-xs uppercase tracking-[0.22em] hover:bg-white hover:text-[#FF0000] transition-colors"
          >
            Read Docs
          </a>
        </div>
      </div>

      {/* Bottom Cinematic Video with 100px Red Gradient Blend */}
      <div className="relative w-full shrink-0">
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
      </div>
    </footer>
  );
}
