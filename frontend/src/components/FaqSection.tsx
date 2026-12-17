import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { FAQ_ITEMS } from "../data/showcaseContent";

export function FaqSection() {
  const reduced = useReducedMotion();
  const [openId, setOpenId] = useState<string | null>(FAQ_ITEMS[0].id);

  return (
    <section
      id="faq"
      className="relative w-full bg-[#FF0000] text-white py-20 md:py-28 border-t border-white/20"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 pb-10 md:pb-12">
          <div className="md:col-span-7">
            <p className="text-[11px] uppercase tracking-[0.22em] text-white/85 font-medium mb-3">
              Architecture &amp; CI Contracts
            </p>
            <h2 className="font-serif italic text-[40px] sm:text-[52px] md:text-[64px] tracking-[-0.02em] leading-[1.02] text-white">
              Frequently Asked{" "}
              <span className="text-black">Questions.</span>
            </h2>
          </div>
          <div className="md:col-span-5 flex items-end">
            <p className="text-white/90 text-[15px] leading-relaxed max-w-[440px]">
              Deterministic grading, token safety margins, baseline compatibility, and Hermes Agent
              protocol rules explained without hand-waving.
            </p>
          </div>
        </div>

        <div className="divide-y divide-white/25 border-y border-white/25">
          {FAQ_ITEMS.map((item) => {
            const isOpen = openId === item.id;
            return (
              <div key={item.id} className="py-5">
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`faq-panel-${item.id}`}
                  onClick={() => setOpenId(isOpen ? null : item.id)}
                  className="w-full flex items-center justify-between gap-4 text-left group cursor-pointer"
                >
                  <span className="text-base sm:text-lg font-medium text-white group-hover:text-black transition-colors">
                    {item.question}
                  </span>
                  <span
                    aria-hidden="true"
                    className="shrink-0 w-8 h-8 rounded-full border border-white/35 bg-black/20 group-hover:bg-white group-hover:text-[#FF0000] flex items-center justify-center font-mono text-sm transition-colors"
                  >
                    {isOpen ? "−" : "+"}
                  </span>
                </button>

                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div
                      id={`faq-panel-${item.id}`}
                      initial={reduced ? { opacity: 1 } : { height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={reduced ? { opacity: 0 } : { height: 0, opacity: 0 }}
                      transition={{ duration: 0.22 }}
                      className="overflow-hidden"
                    >
                      <p className="pt-3 pr-12 text-sm text-white/90 font-light leading-relaxed max-w-4xl">
                        {item.answer}
                      </p>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
export default FaqSection;
