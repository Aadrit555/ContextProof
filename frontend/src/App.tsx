import { FilmGrain } from "./components/FilmGrain";
import { FooterVideoSection } from "./components/FooterVideoSection";
import { HeroSection } from "./components/HeroSection";
import { Navbar } from "./components/Navbar";
import { QuickStartSection } from "./components/QuickStartSection";
import { ScrollProgressRail } from "./components/ScrollProgressRail";
import { WhatIsSection } from "./components/WhatIsSection";

export function App() {
  return (
    <div className="relative min-h-screen w-full bg-[#0C0C0C] text-[#F5F5F5] font-sans">
      <FilmGrain />
      <ScrollProgressRail />
      <Navbar />
      <main>
        <HeroSection />
        <WhatIsSection />
        <QuickStartSection />
      </main>
      <FooterVideoSection />
    </div>
  );
}

export default App;
