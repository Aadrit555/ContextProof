import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { BackToTop } from "./components/BackToTop";
import { CookieBanner } from "./components/CookieBanner";
import { FeedbackModal } from "./components/FeedbackModal";
import { FilmGrain } from "./components/FilmGrain";
import { FooterSection } from "./components/FooterSection";
import { HeroSection } from "./components/HeroSection";
import { Navbar } from "./components/Navbar";
import { ScrollProgressRail } from "./components/ScrollProgressRail";
import { SearchModal } from "./components/SearchModal";
import { WhatIsSection } from "./components/WhatIsSection";
import { captureUtmParams, type UtmParams } from "./utils/utm";

const EvaluationScaleSection = lazy(() =>
  import("./components/EvaluationScaleSection").then((m) => ({
    default: m.EvaluationScaleSection,
  }))
);
const DownloadSection = lazy(() =>
  import("./components/DownloadSection").then((m) => ({
    default: m.DownloadSection,
  }))
);
const QuickStartSection = lazy(() =>
  import("./components/QuickStartSection").then((m) => ({
    default: m.QuickStartSection,
  }))
);
const FaqSection = lazy(() =>
  import("./components/FaqSection").then((m) => ({
    default: m.FaqSection,
  }))
);

function SectionLoading() {
  return (
    <div
      role="status"
      aria-label="Loading section"
      className="w-full py-16 flex items-center justify-center gap-3 text-xs font-mono text-white/80"
    >
      <span className="w-2.5 h-2.5 rounded-full bg-white animate-pulse" />
      <span>Loading evaluation module...</span>
    </div>
  );
}

export function App() {
  const [theme, setTheme] = useState<"red" | "noir">(() => {
    try {
      return localStorage.getItem("cp_theme") === "noir" ? "noir" : "red";
    } catch {
      return "red";
    }
  });
  const [searchOpen, setSearchOpen] = useState(false);
  const [utm] = useState<UtmParams>(() => captureUtmParams());

  useEffect(() => {
    if (theme === "noir") {
      document.documentElement.setAttribute("data-theme", "noir");
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
    try {
      localStorage.setItem("cp_theme", theme);
    } catch {
      // storage optional
    }
  }, [theme]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "red" ? "noir" : "red"));
  }, []);

  const openSearch = useCallback(() => setSearchOpen(true), []);
  const closeSearch = useCallback(() => setSearchOpen(false), []);

  return (
    <div className="cp-theme-surface relative min-h-screen w-full bg-[#FF0000] text-white font-sans">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[80] focus:bg-white focus:text-[#FF0000] focus:px-4 focus:py-2 focus:rounded-full focus:font-semibold focus:text-xs focus:shadow-lg"
      >
        Skip to content
      </a>
      <FilmGrain />
      <ScrollProgressRail />
      <Navbar theme={theme} onToggleTheme={toggleTheme} onOpenSearch={openSearch} />
      <main id="main-content">
        <HeroSection />
        <WhatIsSection />
        <Suspense fallback={<SectionLoading />}>
          <EvaluationScaleSection />
          <DownloadSection />
          <QuickStartSection />
          <FaqSection />
        </Suspense>
      </main>
      <FooterSection utm={utm} />
      <SearchModal open={searchOpen} onClose={closeSearch} />
      <FeedbackModal utm={utm} />
      <BackToTop />
      <CookieBanner />
    </div>
  );
}

export default App;
