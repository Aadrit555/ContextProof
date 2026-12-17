import { useState } from "react";
import { motion } from "motion/react";
import { GITHUB_URL } from "../data/showcaseContent";

const LINKS = [
  { href: "#overview", label: "Overview" },
  { href: "#what-it-is", label: "About" },
  { href: "#scale", label: "Eval Scale" },
  { href: "#download", label: "Download" },
  { href: "#quickstart", label: "Quick Start" },
  { href: "#faq", label: "FAQ" },
];

export function Navbar({
  theme,
  onToggleTheme,
  onOpenSearch,
}: {
  theme: "red" | "noir";
  onToggleTheme: () => void;
  onOpenSearch: () => void;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <motion.header
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.5 }}
      className="no-print sticky top-0 z-50 backdrop-blur-md bg-[#FF0000]/90 border-b border-white/20"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16 h-16 flex items-center justify-between gap-4">
        <a
          href="#overview"
          className="inline-flex items-center gap-2.5 group shrink-0"
          aria-label="ContextProof Home"
        >
          <svg
            width="24"
            height="24"
            viewBox="0 0 80 80"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <path
              d="M28 8H12C9.79086 8 8 9.79086 8 12V68C8 70.2091 9.79086 72 12 72H28"
              stroke="white"
              strokeWidth="7"
              strokeLinecap="square"
            />
            <path
              d="M52 8H68C70.2091 8 72 9.79086 72 12V68C72 70.2091 70.2091 72 68 72H52"
              stroke="white"
              strokeWidth="7"
              strokeLinecap="square"
            />
            <path
              fillRule="evenodd"
              clipRule="evenodd"
              d="M40 20L54 40L40 60L26 40L40 20Z"
              fill="black"
            />
          </svg>
          <span className="font-serif italic tracking-[-0.02em] leading-none text-[19px] md:text-[21px] text-white">
            context<span className="text-black font-semibold">.</span>proof
          </span>
        </a>

        <nav
          aria-label="Primary navigation"
          className="flex items-center gap-3 sm:gap-5 md:gap-6 text-[13px]"
        >
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="hidden lg:inline text-white/85 hover:text-white transition-colors"
            >
              {link.label}
            </a>
          ))}

          <button
            type="button"
            onClick={onOpenSearch}
            aria-label="Search site documentation (Ctrl+K)"
            className="inline-flex items-center gap-1.5 bg-black/25 hover:bg-black/40 border border-white/25 text-white text-xs font-mono px-2.5 py-1 rounded-full transition-colors cursor-pointer"
          >
            <span>Search</span>
            <kbd className="hidden sm:inline text-[10px] opacity-80">Ctrl+K</kbd>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-pressed={theme === "noir"}
            aria-label={`Switch theme (current: ${theme})`}
            className="hidden sm:inline-flex items-center gap-1 bg-black/25 hover:bg-black/40 border border-white/25 text-white text-xs font-mono px-2.5 py-1 rounded-full transition-colors cursor-pointer"
          >
            {theme === "red" ? "Red" : "Noir"}
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-expanded={mobileOpen}
            aria-label="Toggle mobile menu"
            className="lg:hidden inline-flex items-center bg-black/25 hover:bg-black/40 border border-white/25 text-white text-xs font-mono px-2.5 py-1 rounded-full cursor-pointer"
          >
            {mobileOpen ? "Close" : "Menu"}
          </button>

          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center bg-white hover:bg-white/90 text-[#FF0000] text-[13px] font-semibold px-4 py-1.5 rounded-full transition-colors shrink-0"
          >
            GitHub ↗
          </a>
        </nav>
      </div>

      {mobileOpen && (
        <div className="lg:hidden border-t border-white/20 bg-black/35 backdrop-blur-md px-5 py-4 flex flex-col gap-2.5 text-sm">
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              onClick={() => setMobileOpen(false)}
              className="py-1 text-white hover:underline"
            >
              {link.label}
            </a>
          ))}
          <button
            type="button"
            onClick={() => {
              onToggleTheme();
              setMobileOpen(false);
            }}
            className="sm:hidden text-left py-1 font-mono text-xs text-white/90 cursor-pointer"
          >
            Theme: {theme === "red" ? "Uniform Red (#FF0000)" : "Noir (#0C0C0C)"}
          </button>
        </div>
      )}
    </motion.header>
  );
}
