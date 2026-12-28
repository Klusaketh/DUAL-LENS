"use client";

import { motion, useMotionValueEvent, useScroll, useTransform } from "motion/react";
import { useRef, useState, useSyncExternalStore } from "react";
import { WIDTH } from "@/site/nav";

const STAGES = [
  ["Teams hand in", "Documents, project details and links. The server takes out the text and reads the public code once.", "One frozen package"],
  ["Two AIs read it", "Both score the same package against the same approved rubric, in separate requests.", "Two independent totals"],
  ["A rule compares", "Every quote is checked, every total is added up again, and the difference is compared with 5 marks.", "Agreed, or not"],
  ["The result is fixed", "The mean of both totals when they agree. The scores of a judge when they do not.", "One locked result"],
];

const QUERY = "(prefers-reduced-motion: reduce)";
const watchMotion = (change: () => void) => {
  const media = window.matchMedia(QUERY);
  media.addEventListener("change", change);
  return () => media.removeEventListener("change", change);
};

/**
 * True when the visitor asks for less motion. The server always answers false, and React renders again
 * after hydration with the real value, so the page never keeps a wrong server state.
 */
function usePrefersLessMotion(): boolean {
  return useSyncExternalStore(watchMotion, () => window.matchMedia(QUERY).matches, () => false);
}

/** Four stages on one line. The line fills while the section scrolls past, and every stage it reaches lights up. */
export function Process() {
  const section = useRef<HTMLElement>(null);
  const still = usePrefersLessMotion();
  const { scrollYProgress } = useScroll({ target: section, offset: ["start 65%", "end 75%"] });
  const fill = useTransform(scrollYProgress, [0, 1], [0, 1]);
  const [reached, setReached] = useState(0);
  useMotionValueEvent(scrollYProgress, "change", (value) => setReached(Math.min(4, Math.floor(value * 4 + 0.35))));
  const lit = still ? 4 : reached;

  return (
    <section id="process" ref={section} className="scroll-mt-16 border-t border-line">
      <div className={`${WIDTH} py-24 sm:py-32`}>
        <div className="grid gap-8 lg:grid-cols-12 lg:gap-10">
          <div className="lg:col-span-6">
            <h2 className="text-balance text-[clamp(2rem,4.2vw,3.25rem)] font-semibold leading-[1.05] tracking-[-0.035em]">
              From submission to decision, in four stages.
            </h2>
          </div>
          <p className="max-w-md self-end leading-relaxed text-soft lg:col-span-5 lg:col-start-8">
            No AI decides a result. It only suggests scores that the rule or a judge can use.
          </p>
        </div>
        <ol className="relative mt-20 grid gap-12 pl-10 md:grid-cols-4 md:gap-8 md:pl-0 md:pt-14">
          {/* The track: vertical on phones, horizontal from tablets on */}
          <span aria-hidden className="absolute bottom-2 left-[0.6875rem] top-2 w-px bg-line md:bottom-auto md:left-0 md:right-0 md:top-[0.6875rem] md:h-px md:w-auto" />
          <motion.span aria-hidden style={{ scaleY: still ? 1 : fill }} className="absolute bottom-2 left-[0.6875rem] top-2 w-px origin-top bg-ink md:hidden" />
          <motion.span aria-hidden style={{ scaleX: still ? 1 : fill }} className="absolute left-0 right-0 top-[0.6875rem] hidden h-px origin-left bg-ink md:block" />
          {STAGES.map(([title, text, output], index) => {
            const on = index < lit;
            return (
              <li key={title} className="relative">
                <span aria-hidden className={`absolute -left-10 top-0 flex size-[1.375rem] items-center justify-center rounded-full border transition-colors duration-500 md:-top-14 md:left-0 ${on ? "border-ink bg-ink" : "border-line-strong bg-canvas"}`}>
                  <span className={`text-[0.6875rem] font-semibold transition-colors duration-500 ${on ? "text-white" : "text-muted"}`}>{index + 1}</span>
                </span>
                <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
                <p className="mt-2 text-[0.9375rem] leading-relaxed text-soft">{text}</p>
                <p className="mt-4 text-sm font-medium">{output}</p>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
