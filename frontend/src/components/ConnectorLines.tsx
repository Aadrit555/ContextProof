import { motion, useReducedMotion } from "motion/react";

export function VerticalConnector({
  heightClass = "h-16 sm:h-24",
}: {
  heightClass?: string;
}) {
  const reduced = useReducedMotion();

  return (
    <div
      className={`relative flex flex-col items-center justify-between ${heightClass} w-4 mx-auto`}
      aria-hidden="true"
    >
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
      <motion.div
        initial={reduced ? { scaleY: 1 } : { scaleY: 0 }}
        whileInView={{ scaleY: 1 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
        style={{ originY: 0 }}
        className="w-px flex-1 bg-white/50"
      />
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
    </div>
  );
}

export function HorizontalRule({ className = "" }: { className?: string }) {
  const reduced = useReducedMotion();

  return (
    <div className={`relative flex items-center w-full ${className}`} aria-hidden="true">
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
      <motion.div
        initial={reduced ? { scaleX: 1 } : { scaleX: 0 }}
        whileInView={{ scaleX: 1 }}
        viewport={{ once: true, amount: 0.3 }}
        transition={{ duration: 0.75, ease: [0.22, 1, 0.36, 1] }}
        style={{ originX: 0 }}
        className="h-px flex-1 bg-white/45"
      />
      <span className="w-1.5 h-1.5 rounded-full bg-white shrink-0" />
    </div>
  );
}

export function BranchConnector() {
  const reduced = useReducedMotion();

  return (
    <div className="w-full max-w-6xl mx-auto px-6" aria-hidden="true">
      <svg
        viewBox="0 0 1200 76"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-12 sm:h-16 overflow-visible"
      >
        <motion.path
          d="M600 0V38M600 38H200V76M600 38V76M600 38H1000V76"
          stroke="rgba(255,255,255,0.5)"
          strokeWidth="1.25"
          initial={reduced ? { pathLength: 1 } : { pathLength: 0 }}
          whileInView={{ pathLength: 1 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
        />
        <circle cx="600" cy="4" r="3.5" fill="white" />
        <circle cx="600" cy="38" r="3" fill="white" />
        <circle cx="200" cy="72" r="3.5" fill="white" />
        <circle cx="600" cy="72" r="3.5" fill="white" />
        <circle cx="1000" cy="72" r="3.5" fill="white" />
      </svg>
    </div>
  );
}
