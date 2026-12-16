import { motion, useReducedMotion, useScroll, useSpring } from "motion/react";

export function ScrollProgressRail() {
  const reduced = useReducedMotion();
  const { scrollYProgress } = useScroll();
  const scaleY = useSpring(scrollYProgress, {
    stiffness: 140,
    damping: 26,
    restDelta: 0.001,
  });

  if (reduced) {
    return null;
  }

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-y-0 inset-x-0 z-30 hidden xl:flex justify-between px-5"
    >
      {/* Left edge architectural guide + live scroll beam */}
      <div className="relative h-full w-px bg-white/15">
        <motion.div
          style={{ scaleY, originY: 0 }}
          className="absolute top-0 left-0 w-px h-full bg-white"
        />
        <span className="absolute top-24 -left-[3px] w-[7px] h-[7px] rounded-full border border-white bg-[#FF0000]" />
        <span className="absolute bottom-16 -left-[3px] w-[7px] h-[7px] rounded-full border border-white bg-[#FF0000]" />
      </div>

      {/* Right edge architectural guide + live scroll beam */}
      <div className="relative h-full w-px bg-white/15">
        <motion.div
          style={{ scaleY, originY: 0 }}
          className="absolute top-0 left-0 w-px h-full bg-white"
        />
        <span className="absolute top-24 -left-[3px] w-[7px] h-[7px] rounded-full border border-white bg-[#FF0000]" />
        <span className="absolute bottom-16 -left-[3px] w-[7px] h-[7px] rounded-full border border-white bg-[#FF0000]" />
      </div>
    </div>
  );
}
