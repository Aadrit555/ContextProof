import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { EVALUATION_SCALE_TIERS } from "../data/showcaseContent";
import SplitFlapText from "./SplitFlapText";
import WakeSlider from "./WakeSlider";

export function EvaluationScaleSection() {
  const reduced = useReducedMotion();
  const [tierIndex, setTierIndex] = useState(1); // Default: 4096 (verified RTX 3050 A run)
  const tier = EVALUATION_SCALE_TIERS[tierIndex] ?? EVALUATION_SCALE_TIERS[1];

  return (
    <section
      id="scale"
      className="relative w-full bg-[#FF0000] text-white py-20 md:py-28 border-t border-white/20"
    >
      <div className="max-w-[1600px] mx-auto px-5 sm:px-8 md:px-12 lg:px-16">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 md:gap-10 pb-10 md:pb-12">
          <div className="md:col-span-8">
            <p className="text-[11px] uppercase tracking-[0.22em] text-white/85 font-medium mb-3">
              Interactive Contract Calibration · Wake Slider
            </p>
            <h2 className="font-serif italic text-[40px] sm:text-[52px] md:text-[64px] tracking-[-0.02em] leading-[1.02] text-white">
              Evaluation{" "}
              <span className="text-black">Scale Matrix.</span>
            </h2>
          </div>
          <div className="md:col-span-4 flex items-end">
            <p className="text-white/90 text-[15px] leading-relaxed max-w-[400px]">
              Drag across context budgets to inspect token safety margins, evidence placement
              depth, and deterministic CI gate triggers at each window size.
            </p>
          </div>
        </div>

        <motion.div
          initial={reduced ? { opacity: 1 } : { opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.2 }}
          transition={{ duration: 0.55 }}
          className="bg-black/20 rounded-2xl ring-1 ring-white/25 p-6 md:p-8 space-y-8"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-3">
              <span className="text-[11px] font-mono uppercase tracking-[0.2em] text-white/80 block">
                Active Window Target
              </span>
              <SplitFlapText
                text={tier.label}
                loop={false}
                intro={false}
                tileColor="#ffffff"
                textColor="#000000"
                fontSize="clamp(20px, 3vw, 34px)"
                padTo={9}
                gap={5}
                tileRadius={6}
                flipsPerChar={4}
              />
              <h3 className="text-xl sm:text-2xl font-serif italic text-white">
                {tier.tokens.toLocaleString()} Tokens · {tier.profile}
              </h3>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {EVALUATION_SCALE_TIERS.map((preset) => (
                <button
                  key={preset.tokens}
                  type="button"
                  onClick={() => setTierIndex(preset.index)}
                  className={`px-3.5 py-1.5 rounded-full text-xs font-mono transition-colors cursor-pointer ${
                    tierIndex === preset.index
                      ? "bg-white text-[#FF0000] font-semibold"
                      : "bg-black/25 text-white/85 hover:bg-black/40 border border-white/20"
                  }`}
                >
                  {Math.round(preset.tokens / 1024)}K
                </button>
              ))}
            </div>
          </div>

          <div className="pt-2">
            <WakeSlider
              value={tierIndex}
              onChange={(val) => setTierIndex(Math.round(val))}
              min={0}
              max={EVALUATION_SCALE_TIERS.length - 1}
              step={1}
              bars={36}
              height={68}
              restHeight={14}
              gap={5}
              fillColor="#ffffff"
              trackColor="rgba(0, 0, 0, 0.28)"
              crestColor="#ffffff"
              ariaLabel="Evaluation Context Window Scale"
              showValue
              formatValue={(val) => {
                const match = EVALUATION_SCALE_TIERS[Math.round(val)];
                return match ? `${Math.round(match.tokens / 1024)}K` : "4K";
              }}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-black/25 rounded-xl p-4 ring-1 ring-white/15">
              <div className="text-[11px] font-mono uppercase tracking-[0.18em] text-white/75">
                Token Safety Margin
              </div>
              <div className="text-xl font-semibold text-white mt-1">
                +{tier.marginPct}% → {tier.effectiveTokens.toLocaleString()} eff.
              </div>
            </div>
            <div className="bg-black/25 rounded-xl p-4 ring-1 ring-white/15">
              <div className="text-[11px] font-mono uppercase tracking-[0.18em] text-white/75">
                Evidence Placement
              </div>
              <div className="text-xl font-semibold text-white mt-1">
                {tier.positions.join(" · ")}
              </div>
            </div>
            <div className="bg-black/25 rounded-xl p-4 ring-1 ring-white/15">
              <div className="text-[11px] font-mono uppercase tracking-[0.18em] text-white/75">
                Gate Behavior
              </div>
              <div className="text-xl font-semibold text-white mt-1">
                {tier.verdictHint}
              </div>
            </div>
          </div>

          <p className="text-sm text-white/95 font-light leading-relaxed">{tier.note}</p>

          <div className="border-t border-white/20 pt-5 grid grid-cols-1 md:grid-cols-12 gap-4 items-center text-xs font-mono">
            <div className="md:col-span-5 text-white/85">
              Verified RTX 3050 A Run (<code className="text-white">Qwen2-0.5B</code> vs{" "}
              <code className="text-white">Qwen2.5-0.5B-Instruct</code>)
            </div>
            <div className="md:col-span-7 flex flex-wrap gap-3 md:justify-end">
              <span className="px-3 py-1 rounded-full bg-white text-[#FF0000] font-semibold">
                {tier.singleFactAcc}
              </span>
              <span className="px-3 py-1 rounded-full bg-black/30 text-white border border-white/25">
                {tier.midContextDip}
              </span>
              <span className="px-3 py-1 rounded-full bg-black/30 text-white border border-white/25">
                105,867 actual vs 101,076 est (+4.74%)
              </span>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
