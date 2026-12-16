import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useSpring } from "motion/react";

/**
 * Animated white vector line that draws horizontally across a split section as it enters view.
 */
export function HorizontalConnector({ className = "" }: { className?: string }) {
  const reduced = useReducedMotion();

  return (
    <div className={`relative flex items-center w-full ${className}`} aria-hidden="true">
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
      <motion.div
        initial={reduced ? { scaleX: 1 } : { scaleX: 0 }}
        whileInView={{ scaleX: 1 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
        style={{ originX: 0 }}
        className="h-px flex-1 bg-white/55"
      />
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
    </div>
  );
}

/**
 * Scroll-driven diagonal/orthogonal white connector linking left and right sides across the canvas.
 */
export function CrossStageConnector({
  direction = "left-to-right",
}: {
  direction?: "left-to-right" | "right-to-left";
}) {
  const reduced = useReducedMotion();
  const ref = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start 88%", "end 45%"],
  });
  const pathLength = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 22,
  });

  const d =
    direction === "left-to-right"
      ? "M 180 0 V 48 H 1020 V 96"
      : "M 1020 0 V 48 H 180 V 96";
  const startX = direction === "left-to-right" ? 180 : 1020;
  const endX = direction === "left-to-right" ? 1020 : 180;

  return (
    <div ref={ref} className="w-full max-w-7xl mx-auto px-6 sm:px-12" aria-hidden="true">
      <svg
        viewBox="0 0 1200 96"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-14 sm:h-24 overflow-visible"
      >
        <path
          d={d}
          stroke="rgba(255,255,255,0.18)"
          strokeWidth="1"
        />
        <motion.path
          d={d}
          stroke="rgba(255,255,255,0.85)"
          strokeWidth="1.25"
          style={reduced ? undefined : { pathLength }}
        />
        <circle cx={startX} cy="3" r="3.5" fill="white" />
        <circle cx={startX} cy="48" r="2.5" fill="white" />
        <circle cx={endX} cy="48" r="2.5" fill="white" />
        <circle cx={endX} cy="93" r="3.5" fill="white" />
      </svg>
    </div>
  );
}
