import { motion } from "motion/react";
import { GITHUB_URL } from "../data/showcaseContent";

const LINKS = [
  { href: "#overview", label: "Overview" },
  { href: "#what-it-is", label: "What It Is" },
  { href: "#quickstart", label: "Quick Start" },
];

export function Navbar() {
  return (
    <motion.header
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
      className="sticky top-0 z-40 w-full bg-[#FF0000]/95 backdrop-blur-xs border-b border-white/25"
    >
      <div className="max-w-6xl mx-auto px-6 sm:px-10 h-16 flex items-center justify-between gap-4">
        <a
          href="#overview"
          className="text-white text-xs uppercase tracking-[0.28em] font-semibold hover:opacity-80 transition-opacity"
        >
          ContextProof
        </a>

        <nav
          aria-label="Showcase navigation"
          className="flex flex-wrap items-center gap-x-5 sm:gap-x-8 gap-y-1 text-[11px] sm:text-xs uppercase tracking-[0.2em]"
        >
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-white/85 hover:text-white transition-colors"
            >
              {link.label}
            </a>
          ))}
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="border border-white/60 px-3 py-1 text-white hover:bg-white hover:text-[#FF0000] transition-colors"
          >
            GitHub ↗
          </a>
        </nav>
      </div>
    </motion.header>
  );
}
