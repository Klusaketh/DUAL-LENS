import Link from "next/link";
import { Logo } from "@/components/Logo";
import { SlotMark } from "@/components/ui";
import { delay } from "@/site/nav";

const RULES = [
  ["|A − B| ≤ 5", "Both results valid", "Eligible for automatic finalization", "text-success-ink"],
  ["|A − B| > 5", "Or a result is invalid", "Mandatory human review", "text-warning-ink"],
];

/** The left half of the login page on large screens: the name, the promise and the rule. */
export function BrandPanel() {
  return (
    <aside className="hidden flex-col justify-between border-r border-line px-12 py-10 lg:flex xl:px-16">
      <Link href="/" aria-label="Dual Lens website" className="w-fit"><Logo /></Link>
      <div className="max-w-lg py-10">
        <p className="fade-up font-mono text-[0.6875rem] uppercase tracking-[0.14em] text-muted" style={delay(0)}>AI-assisted hackathon evaluation</p>
        <h2 className="mt-6 text-[clamp(2.5rem,4vw,3.75rem)] font-semibold leading-[0.98] tracking-[-0.045em]">
          <span className="line"><span className="rise" style={delay(100)}>Two Perspectives.</span></span>
          <span className="line"><span className="rise" style={delay(220)}>One Fair Evaluation<span className="text-brand">.</span></span></span>
        </h2>
        <div className="fade-up mt-12 flex items-center gap-3 text-sm text-soft" style={delay(420)}>
          <SlotMark slot="A" /> <span aria-hidden className="h-px w-8 bg-eval-a" />
          <span className="rounded-md bg-ink px-2 py-1 font-mono text-[0.6875rem] text-white">verify</span>
          <span aria-hidden className="h-px w-8 bg-eval-b" /> <SlotMark slot="B" />
          <span className="ml-1">Two independent evaluations, one fixed rule.</span>
        </div>
        <dl className="fade-up mt-8 border-t border-line" style={delay(520)}>
          {RULES.map(([rule, condition, outcome, tone]) => (
            <div key={rule} className="grid grid-cols-[7.5rem_1fr] gap-4 border-b border-line py-4">
              <dt className="font-mono text-sm text-ink">{rule}</dt>
              <dd className="text-sm">
                <span className="text-muted">{condition} → </span><span className={`font-medium ${tone}`}>{outcome}</span>
              </dd>
            </div>
          ))}
        </dl>
      </div>
      <p className="font-mono text-[0.6875rem] text-muted">© 2026 Dual Lens · Prototype</p>
    </aside>
  );
}
