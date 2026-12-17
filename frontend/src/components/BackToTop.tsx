import { useEffect, useState } from "react";
import { useReducedMotion } from "motion/react";

export function BackToTop() {
  const reduced = useReducedMotion();
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const onScroll = () => setVisible(window.scrollY > 480);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  if (!visible) return null;

  return (
    <button
      type="button"
      onClick={() =>
        window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" })
      }
      aria-label="Scroll back to top"
      className="no-print fixed bottom-5 right-40 z-40 inline-flex items-center gap-1.5 bg-black/45 hover:bg-black/65 border border-white/30 text-white text-xs font-mono px-3.5 py-2.5 rounded-full backdrop-blur-sm transition-colors cursor-pointer"
    >
      <span>Top ↑</span>
    </button>
  );
}
