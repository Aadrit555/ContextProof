import { DownloadSection } from "./components/DownloadSection";
import { EvaluationScaleSection } from "./components/EvaluationScaleSection";
import { FilmGrain } from "./components/FilmGrain";
import { FooterSection } from "./components/FooterSection";
import { HeroSection } from "./components/HeroSection";
import { Navbar } from "./components/Navbar";
import { QuickStartSection } from "./components/QuickStartSection";
import { ScrollProgressRail } from "./components/ScrollProgressRail";
import { WhatIsSection } from "./components/WhatIsSection";

export function App() {
  return (
    <div className="relative min-h-screen w-full bg-[#FF0000] text-white font-sans">
      <FilmGrain />
      <ScrollProgressRail />
      <Navbar />
      <main>
        <HeroSection />
        <WhatIsSection />
        <EvaluationScaleSection />
        <DownloadSection />
        <QuickStartSection />
      </main>
      <FooterSection />
    </div>
  );
}

export default App;
