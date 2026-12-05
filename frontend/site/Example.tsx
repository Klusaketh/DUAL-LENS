"use client";

import { motion } from "motion/react";
import { useState } from "react";
import { SlotMark } from "@/components/ui";
import { WIDTH } from "@/site/nav";
import { SectionIndex } from "@/site/SectionIndex";

const EXAMPLES = {
  a: { name: "Example A", a: 82, b: 85 },
  b: { name: "Example B", a: 78, b: 85 },
};
const FROM = 70;
const TO = 95;
const LIMIT = 5;
const EASE = [0.22, 1, 0.36, 1] as const;
const at = (value: number) => `${((value - FROM) / (TO - FROM)) * 100}%`;

/** The 5-mark rule on a number line: the gap between A and B against the allowed band. */
export function Example() {
  const [chosen, setChosen] = useState<keyof typeof EXAMPLES>("a");
  const { a, b } = EXAMPLES[chosen];
  const low = Math.min(a, b);
  const difference = Math.abs(a - b);
  const within = difference <= LIMIT;
  const motionProps = { transition: { duration: 0.7, ease: EASE } };

  return (
    <section id="example" className="scroll-mt-16 border-t border-line">
      <div className={`${WIDTH} grid gap-14 py-24 sm:py-32 lg:grid-cols-12 lg:gap-10`}>
        <div className="lg:col-span-4">
          <SectionIndex number="04" name="Evaluation example" />
          <h2 className="reveal mt-8 text-balance text-[clamp(2rem,4.2vw,3.25rem)] font-semibold leading-[1.05] tracking-[-0.035em]">
            What the 5-mark rule looks like.
          </h2>
          <p className="reveal mt-6 leading-relaxed text-soft">
            The engine compares the two overall scores. If both results are valid and they are at most 5 marks apart,
            the submission is eligible for automatic finalization. Otherwise a human evaluator decides.
          </p>
          <div role="tablist" aria-label="Choose an example" className="reveal mt-8 inline-flex rounded-full border border-line bg-surface p-1">
            {(Object.keys(EXAMPLES) as (keyof typeof EXAMPLES)[]).map((key) => (
              <button key={key} type="button" role="tab" aria-selected={chosen === key} onClick={() => setChosen(key)}
                className={`relative rounded-full px-4 py-1.5 text-sm font-medium transition-colors duration-300 ${chosen === key ? "text-white" : "text-soft hover:text-ink"}`}>
                {chosen === key && <motion.span layoutId="example-pill" className="absolute inset-0 rounded-full bg-ink" transition={{ duration: 0.4, ease: EASE }} />}
                <span className="relative">{EXAMPLES[key].name}</span>
              </button>
            ))}
          </div>
        </div>

        <figure className="reveal rounded-2xl border border-line bg-surface p-6 shadow-[0_1px_2px_rgb(23_25_29/0.03)] sm:p-9 lg:col-span-8">
          <dl className="grid grid-cols-3 gap-4 border-b border-line pb-7">
            {([["A", a], ["B", b]] as const).map(([slot, total]) => (
              <div key={slot}>
                <dt className="flex items-center gap-2 text-[0.8125rem] font-medium text-muted"><SlotMark slot={slot} className="size-5 text-[0.6875rem]" /> <span className="max-sm:sr-only">Evaluator {slot}</span></dt>
                <dd className="mt-3 flex items-baseline gap-1">
                  <motion.span key={`${chosen}${slot}`} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} {...motionProps}
                    className="text-[clamp(2rem,4vw,3rem)] font-semibold leading-none tracking-tight tabular-nums">{total}</motion.span>
                  <span className="text-sm text-muted">/100</span>
                </dd>
              </div>
            ))}
            <div>
              <dt className="text-[0.8125rem] font-medium text-muted">Difference</dt>
              <dd className="mt-3 flex items-baseline gap-1.5">
                <motion.span key={`${chosen}d`} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} {...motionProps}
                  className={`text-[clamp(2rem,4vw,3rem)] font-semibold leading-none tracking-tight tabular-nums ${within ? "text-ink" : "text-warning-ink"}`}>{difference}</motion.span>
                <span className="text-sm text-muted">marks</span>
              </dd>
            </div>
          </dl>

          {/* The number line */}
          <div aria-hidden className="relative mt-12 h-28">
            <div className="absolute inset-x-0 top-12 h-px bg-line-strong" />
            {Array.from({ length: (TO - FROM) / 5 + 1 }, (_, index) => FROM + index * 5).map((tick) => (
              <div key={tick} className="absolute top-12 -translate-x-1/2" style={{ left: at(tick) }}>
                <div className="mx-auto h-2 w-px bg-line-strong" />
                <p className="mt-2 font-mono text-[0.6875rem] text-muted">{tick}</p>
              </div>
            ))}
            {/* The allowed band: 5 marks from the lower score */}
            <motion.div className="absolute top-8 h-8 rounded-md border border-dashed border-success/50 bg-success-bg/70"
              animate={{ left: at(low), width: `${(LIMIT / (TO - FROM)) * 100}%` }} {...motionProps} />
            {/* The gap between A and B */}
            <motion.div className={`absolute top-[2.875rem] h-1.5 rounded-full ${within ? "bg-success" : "bg-warning"}`}
              animate={{ left: at(low), width: `${(difference / (TO - FROM)) * 100}%` }} {...motionProps} />
            <Marker slot="A" value={a} />
            <Marker slot="B" value={b} />
            <motion.p className="absolute top-[5.75rem] -translate-x-1/2 whitespace-nowrap font-mono text-[0.6875rem] text-success-ink"
              animate={{ left: at(low + LIMIT / 2) }} {...motionProps}>allowed: 5</motion.p>
          </div>

          <motion.p key={chosen} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.5, delay: 0.25 }}
            className={`mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl px-4 py-3.5 text-sm ${within ? "bg-success-bg text-success-ink" : "bg-warning-bg text-warning-ink"}`}>
            <span className="font-semibold">{within ? "Eligible for automatic finalization" : "Human review required"}</span>
            <span className="opacity-90">
              {within
                ? `${difference} ≤ 5. Under the current policy the final score is the mean: ${(a + b) / 2}.`
                : `${difference} > 5. An assigned evaluator sets the final scores and writes a justification.`}
            </span>
          </motion.p>
          <figcaption className="mt-6 font-mono text-[0.6875rem] text-muted">
            Within the limit means eligible, not proven correct. Two close scores show agreement, not accuracy.
          </figcaption>
        </figure>
      </div>
    </section>
  );
}

function Marker({ slot, value }: { slot: "A" | "B"; value: number }) {
  return (
    <motion.div className="absolute top-[2.375rem] -translate-x-1/2" animate={{ left: at(value) }} transition={{ duration: 0.7, ease: EASE }}>
      <span className={`block size-5 border-2 border-surface shadow-[0_0_0_1px_var(--color-line-strong)] ${slot === "A" ? "rounded-full bg-eval-a" : "rotate-45 rounded-[3px] bg-eval-b"}`} />
      <span className={`absolute -top-6 left-1/2 -translate-x-1/2 font-mono text-[0.6875rem] font-medium ${slot === "A" ? "text-eval-a" : "text-brand-2-ink"}`}>{slot}</span>
    </motion.div>
  );
}
