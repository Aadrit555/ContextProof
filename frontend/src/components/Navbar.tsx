import { motion } from "motion/react";
import { GITHUB_URL } from "../data/showcaseContent";

const LINKS = [
  { href: "#overview", label: "Overview" },
  { href: "#what-it-is", label: "About" },
  { href: "#quickstart", label: "Quick Start" },
];

export function Navbar() {
  return (
    <motion.header
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.6 }}
      className="sticky top-0 z-40 w-full bg-[#FF0000]/90 backdrop-blur-xs border-b border-white/15"
    >
      <div className="max-w-7xl mx-auto px-6 sm:px-12 h-16 flex items-center justify-between gap-4">
        <a
          href="#overview"
          className="text-white text-xs uppercase tracking-[0.28em] font-semibold hover:opacity-75 transition-opacity"
        >
          ContextProof
        </a>

        <nav
          aria-label="Showcase navigation"
          className="flex flex-wrap items-center gap-x-6 sm:gap-x-9 gap-y-1 text-[11px] sm:text-xs uppercase tracking-[0.22em]"
        >
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-white/80 hover:text-white transition-colors"
            >
              {link.label}
            </a>
          ))}
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="text-white border-b border-white/60 pb-0.5 hover:border-white transition-colors"
          >
            GitHub ↗
          </a>
        </nav>
      </div>
    </motion.header>
  );
}
