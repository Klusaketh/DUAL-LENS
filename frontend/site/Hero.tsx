import { ArrowDown, ArrowRight } from "lucide-react";
import type { ReactNode } from "react";
import { SlotMark } from "@/components/ui";
import { delay, WIDTH, darkButton } from "@/site/nav";
import { PlatformLink } from "@/site/PlatformLink";

export function Hero() {
  return (
    <section id="top" className="scroll-mt-16 overflow-hidden">
      <div className={WIDTH}>
        <div className="fade-up flex items-center justify-between border-b border-line pb-4 pt-6 font-mono text-[0.6875rem] uppercase tracking-[0.14em] text-muted" style={delay(0)}>
          <span>AI-assisted hackathon evaluation</span>
          <span className="hidden sm:inline">Prototype · 2026</span>
        </div>
        <h1 className="pt-12 text-[clamp(2.875rem,6.6vw,6rem)] font-semibold leading-[0.95] tracking-[-0.045em] sm:pt-14">
          <span className="line"><span className="rise" style={delay(120)}>Two Perspectives.</span></span>
          <span className="line lg:text-right"><span className="rise" style={delay(260)}>One Fair Evaluation<span className="text-brand">.</span></span></span>
        </h1>
        <div className="grid gap-14 pb-20 pt-12 sm:pt-14 lg:grid-cols-12 lg:gap-10 lg:pb-28">
          <div className="flex flex-col justify-between gap-10 lg:col-span-4">
            <div>
              <p className="fade-up max-w-sm text-lg leading-relaxed text-soft" style={delay(420)}>
                Independent AI assessments. Transparent verification. Human oversight when it matters.
              </p>
              <div className="fade-up mt-8 flex flex-wrap items-center gap-x-6 gap-y-4" style={delay(520)}>
                <PlatformLink className={darkButton}>
                  Explore Dual Lens <ArrowRight aria-hidden className="size-4 transition-transform duration-300 group-hover:translate-x-0.5" />
                </PlatformLink>
                <a href="#process" className="group inline-flex items-center gap-2 text-sm font-medium text-ink">
                  See How It Works <ArrowDown aria-hidden className="size-4 transition-transform duration-300 group-hover:translate-y-0.5" />
                </a>
              </div>
            </div>
            <dl className="fade-up grid grid-cols-3 border-t border-line pt-4 font-mono text-[0.6875rem] uppercase tracking-[0.08em] text-muted" style={delay(640)}>
              <div><dt>Evaluators</dt><dd className="mt-1 font-sans text-xl normal-case tracking-tight text-ink">2</dd></div>
              <div><dt>Rule</dt><dd className="mt-1 font-sans text-xl normal-case tracking-tight text-ink">|A − B|</dd></div>
              <div><dt>Limit</dt><dd className="mt-1 font-sans text-xl normal-case tracking-tight text-ink">5 marks</dd></div>
            </dl>
          </div>
          <div className="lg:col-span-8">
            <ConvergenceFigure />
            <p className="fade-up mt-5 border-t border-line pt-3 font-mono text-[0.6875rem] text-muted" style={delay(1700)}>
              Fig. 1 — Example. Two evaluations of the same project meet in one deterministic check.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Node positions in a 760 × 300 drawing, as percentages, so the HTML nodes sit exactly on the lines. */
const box = (x: number, y: number, width: number, height: number) => ({
  left: `${(x / 760) * 100}%`, top: `${(y / 300) * 100}%`, width: `${(width / 760) * 100}%`, height: `${(height / 300) * 100}%`,
});

/**
 * The signature drawing: evaluator A and B take separate paths into the verification engine,
 * and only one line leaves it. The numbers follow the real rule (|82 − 85| = 3 ≤ 5, mean 83.5).
 */
function ConvergenceFigure() {
  return (
    <figure aria-label="Example: evaluator A scores 82 and evaluator B scores 85. The verification engine finds a difference of 3 marks, within the limit of 5, so the result 83.5 is eligible for automatic finalization.">
      {/* Tablets and computers: from left to right */}
      <div className="relative hidden aspect-[760/300] w-full md:block">
        <svg aria-hidden viewBox="0 0 760 300" className="absolute inset-0 size-full overflow-visible" fill="none">
          <path className="fade-up" style={delay(700)} d="M214 64C268 64 268 150 320 150" stroke="var(--color-eval-a)" strokeOpacity="0.09" strokeWidth="34" strokeLinecap="round" />
          <path className="fade-up" style={delay(780)} d="M214 236C268 236 268 150 320 150" stroke="var(--color-eval-b)" strokeOpacity="0.09" strokeWidth="34" strokeLinecap="round" />
          <path className="draw" style={delay(800)} pathLength={1} d="M214 64C268 64 268 150 320 150" stroke="var(--color-eval-a)" strokeWidth="1.5" />
          <path className="draw" style={delay(880)} pathLength={1} d="M214 236C268 236 268 150 320 150" stroke="var(--color-eval-b)" strokeWidth="1.5" />
          <path className="draw" style={delay(1450)} pathLength={1} d="M520 150H572" stroke="var(--color-ink)" strokeWidth="1.5" />
          <circle className="fade-up" style={delay(1450)} cx="572" cy="150" r="3" fill="var(--color-ink)" />
        </svg>
        <Node style={box(0, 20, 214, 88)} order={500}><Score slot="A" provider="openai" total={82} /></Node>
        <Node style={box(0, 192, 214, 88)} order={600}><Score slot="B" provider="anthropic" total={85} /></Node>
        <Node style={box(320, 96, 200, 108)} order={1200} dark><Engine /></Node>
        <Node style={box(578, 86, 182, 128)} order={1550}><Result /></Node>
      </div>

      {/* Phones: from top to bottom */}
      <div className="md:hidden">
        <div className="grid grid-cols-2 gap-3">
          <Node order={500}><Score slot="A" provider="openai" total={82} /></Node>
          <Node order={600}><Score slot="B" provider="anthropic" total={85} /></Node>
        </div>
        <svg aria-hidden viewBox="0 0 300 48" preserveAspectRatio="none" className="block h-12 w-full" fill="none">
          <path className="draw" style={delay(800)} pathLength={1} d="M75 0C75 30 150 20 150 48" stroke="var(--color-eval-a)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
          <path className="draw" style={delay(880)} pathLength={1} d="M225 0C225 30 150 20 150 48" stroke="var(--color-eval-b)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        </svg>
        <Node order={1200} dark><Engine /></Node>
        <div aria-hidden className="mx-auto h-8 w-px bg-ink" />
        <Node order={1550}><Result /></Node>
      </div>
    </figure>
  );
}

function Node({ style, order, dark = false, children }: { style?: React.CSSProperties; order: number; dark?: boolean; children: ReactNode }) {
  return (
    <div style={{ ...style, ...delay(order) }}
      className={`fade-up rounded-xl p-3.5 md:absolute ${dark ? "bg-ink text-white shadow-[0_18px_40px_rgb(23_25_29/0.18)]" : "border border-line bg-surface shadow-[0_1px_2px_rgb(23_25_29/0.04),0_10px_30px_rgb(23_25_29/0.06)]"}`}>
      {children}
    </div>
  );
}

function Score({ slot, provider, total }: { slot: "A" | "B"; provider: string; total: number }) {
  return (
    <div className="flex h-full flex-col justify-between gap-2">
      <p className="flex items-center justify-between gap-2 text-xs font-medium text-soft">
        <span className="flex items-center gap-1.5"><SlotMark slot={slot} className="size-4.5 text-[0.625rem]" /> Evaluator {slot}</span>
        <span className="font-mono text-[0.625rem] text-muted max-sm:hidden">{provider}</span>
      </p>
      <div>
        <p className="flex items-baseline gap-1"><span className="text-[1.75rem] font-semibold leading-none tracking-tight tabular-nums">{total}</span><span className="text-[0.6875rem] text-muted">/ 100</span></p>
        <span aria-hidden className="mt-2 block h-1 overflow-hidden rounded-full bg-subtle">
          <span className={`block h-full rounded-full ${slot === "A" ? "bg-eval-a" : "bg-eval-b"}`} style={{ width: `${total}%` }} />
        </span>
      </div>
    </div>
  );
}

function Engine() {
  return (
    <div className="flex h-full flex-col justify-between gap-2 font-mono">
      <p className="text-[0.625rem] uppercase tracking-[0.14em] text-white/55">Verification</p>
      <p className="text-[1.0625rem] tabular-nums">|82 − 85| = 3</p>
      <p className="flex items-center gap-1.5 text-[0.6875rem] text-[#8fd3b3]">
        <span aria-hidden className="size-1.5 rounded-full bg-[#5cc495]" /> 3 ≤ 5 · within the limit
      </p>
    </div>
  );
}

function Result() {
  return (
    <div className="flex h-full flex-col justify-between gap-1.5">
      <p className="flex justify-between gap-2 font-mono text-[0.625rem] uppercase tracking-[0.14em] text-muted"><span>Result</span><span className="normal-case tracking-normal">mean</span></p>
      <p className="text-[1.75rem] font-semibold leading-none tracking-tight tabular-nums">83.5</p>
      <p className="text-[0.6875rem] font-medium leading-snug text-success-ink">Eligible for automatic finalization</p>
    </div>
  );
}
