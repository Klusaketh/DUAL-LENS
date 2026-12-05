import { ArrowRight, Check, Lock, SearchCheck, UserCheck } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/Logo";
import { SlotMark } from "@/components/ui";
import { darkButton, SECTIONS, WIDTH } from "@/site/nav";
import { PlatformLink } from "@/site/PlatformLink";
import { SectionIndex } from "@/site/SectionIndex";

const heading = "text-balance text-[clamp(2rem,4.2vw,3.25rem)] font-semibold leading-[1.05] tracking-[-0.035em]";

// --- 01 The problem -----------------------------------------------------------------------------

const DIFFICULTIES = [
  ["Different kinds of work", "Projects arrive as reports, slide decks and repository links. Comparing them on one scale takes care and time."],
  ["One reader, one perspective", "A single evaluator, human or AI, reads every project the same way. Their blind spots go unnoticed."],
  ["Scores without reasons", "A number on its own is hard to explain or to check later, especially when a team asks why."],
];

export function Problem() {
  return (
    <section id="problem" className="scroll-mt-16 border-t border-line">
      <div className={`${WIDTH} grid gap-14 py-24 sm:py-32 lg:grid-cols-12 lg:gap-10`}>
        <div className="lg:col-span-5">
          <SectionIndex number="01" name="The problem" />
          <h2 className={`reveal mt-8 ${heading}`}>Every project is different. Its score should not depend on who happens to read it.</h2>
        </div>
        <ol className="lg:col-span-6 lg:col-start-7 lg:pt-16">
          {DIFFICULTIES.map(([title, text], index) => (
            <li key={title} className="reveal grid grid-cols-[3rem_1fr] gap-x-4 border-t border-line py-7 last:border-b">
              <span className="font-mono text-sm text-muted">({["i", "ii", "iii"][index]})</span>
              <div>
                <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
                <p className="mt-2 leading-relaxed text-soft">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

// --- 02 The approach ----------------------------------------------------------------------------

export function Approach() {
  return (
    <section id="approach" className="scroll-mt-16 bg-ink text-white">
      <div className={`${WIDTH} py-24 sm:py-32`}>
        <SectionIndex number="02" name="The approach" inverse />
        <h2 className="reveal mt-8 max-w-4xl text-[clamp(2.25rem,5vw,4rem)] font-semibold leading-[1.02] tracking-[-0.04em]">
          Two independent readings. <span className="text-white/45">One fixed rule.</span> A person when they disagree.
        </h2>
        <div className="mt-20">
          <ApproachRow glyph={<ParallelGlyph />} title="Independent evaluation"
            text="OpenAI and Anthropic Claude each receive the same frozen input package in a separate request. Neither ever sees the other's answer." />
          <ApproachRow glyph={<span className="font-mono text-xl tracking-tight text-white">|A − B| ≤ 5</span>} title="Deterministic verification"
            text="Plain Python, no AI. Both answers are validated, every total is recalculated on the server and the absolute difference is compared with the limit." />
          <ApproachRow glyph={<HumanGlyph />} title="Human oversight"
            text="A difference above 5 marks, or an invalid or incomplete result, goes to an assigned human evaluator, who must write a justification. The AI results stay stored unchanged." />
        </div>
      </div>
    </section>
  );
}

function ApproachRow({ glyph, title, text }: { glyph: React.ReactNode; title: string; text: string }) {
  return (
    <div className="reveal grid gap-6 border-t border-white/15 py-9 md:grid-cols-12 md:gap-10">
      <div className="flex h-12 items-center md:col-span-4">{glyph}</div>
      <h3 className="text-xl font-semibold tracking-tight md:col-span-3">{title}</h3>
      <p className="leading-relaxed text-white/70 md:col-span-5">{text}</p>
    </div>
  );
}

/** Two paths side by side that never touch. */
function ParallelGlyph() {
  return (
    <svg aria-hidden viewBox="0 0 200 40" className="h-10 w-48" fill="none">
      <path d="M6 12H194" stroke="#8ea6f6" strokeWidth="1.5" />
      <path d="M6 28H194" stroke="#b3a7e0" strokeWidth="1.5" />
      {[[6, 12, "#8ea6f6"], [194, 12, "#8ea6f6"], [6, 28, "#b3a7e0"], [194, 28, "#b3a7e0"]].map(([x, y, colour]) => (
        <circle key={`${x}${y}`} cx={x} cy={y} r="3.5" fill={String(colour)} />
      ))}
    </svg>
  );
}

function HumanGlyph() {
  return (
    <span className="flex items-center gap-4">
      <span className="flex size-10 items-center justify-center rounded-full border border-white/25"><UserCheck aria-hidden className="size-5" /></span>
      <svg aria-hidden viewBox="0 0 120 30" className="h-7 w-28" fill="none">
        <path d="M2 20c10-14 18-14 22-4s10 10 18-2 14-12 20 0 12 10 22 0 16-8 34-6" stroke="white" strokeOpacity="0.6" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    </span>
  );
}

// --- 05 Capabilities ----------------------------------------------------------------------------

const CAPABILITIES = [
  ["Hackathon management", "Deadlines, open and closed submissions, assigned human evaluators."],
  ["Project submissions", "Drafts, GitHub and demo links, PDF, DOCX and PPTX uploads with text extraction."],
  ["Versioned rubrics", "Criteria with maximum marks. An approved version is locked."],
  ["Independent AI evaluation", "Adapters for OpenAI and Anthropic Claude. The prototype runs in mock mode."],
  ["Score verification", "Validation, server-side totals and the inclusive 5-mark limit."],
  ["Human review workspace", "Both results side by side, own scores and a required justification."],
  ["Evidence and feedback", "Feedback for every criterion, with quotes checked against the documents."],
  ["Audit trail and reporting", "A hash-chained log, result reports and CSV export."],
];

const PREVIEW_ROWS = [
  ["Innovation", 16, 17, 20, false],
  ["Technical implementation", 15, 22.5, 25, true],
  ["Problem relevance", 18, 17.5, 20, false],
  ["Usability", 13, 12, 15, false],
] as const;

export function Capabilities() {
  return (
    <section id="capabilities" className="scroll-mt-16 border-t border-line">
      <div className={`${WIDTH} py-24 sm:py-32`}>
        <div className="grid gap-8 lg:grid-cols-12 lg:gap-10">
          <div className="lg:col-span-5">
            <SectionIndex number="05" name="Capabilities" />
            <h2 className={`reveal mt-8 ${heading}`}>What the platform does today.</h2>
          </div>
          <p className="reveal max-w-xl self-end leading-relaxed text-soft lg:col-span-6 lg:col-start-7">
            Everything on this page works in the prototype. AI evaluations currently run in mock mode with scripted answers;
            the adapters for real providers exist but have not been run against live models yet.
          </p>
        </div>

        <div className="mt-16 grid gap-5 lg:grid-cols-12">
          <Preview className="lg:col-span-7" title="Comparison workspace" caption="Interface preview · example data">
            <div className="divide-y divide-line">
              {PREVIEW_ROWS.map(([name, a, b, max, flagged]) => (
                <div key={name} className={`grid grid-cols-[minmax(0,1fr)_2.25rem_minmax(5rem,9rem)_2.25rem] items-center gap-3 px-4 py-3 text-sm ${flagged ? "bg-warning-bg/70" : ""}`}>
                  <span className="truncate text-soft">{name}</span>
                  <span className="text-right font-semibold tabular-nums">{a}</span>
                  <span aria-hidden className="flex h-2 items-center gap-px">
                    <span className="flex h-full flex-1 justify-end bg-subtle"><span className="h-full bg-eval-a" style={{ width: `${(a / max) * 100}%` }} /></span>
                    <span className="h-3.5 w-px bg-ink/40" />
                    <span className="flex h-full flex-1 bg-subtle"><span className="h-full bg-eval-b" style={{ width: `${(b / max) * 100}%` }} /></span>
                  </span>
                  <span className="font-semibold tabular-nums">{b}</span>
                </div>
              ))}
            </div>
            <p className="flex items-center gap-2 border-t border-line px-4 py-3 text-[0.8125rem] font-medium text-warning-ink">
              <span aria-hidden className="size-1.5 rounded-full bg-warning" /> Technical implementation differs by 7.5 of 25 marks
            </p>
          </Preview>

          <div className="grid gap-5 lg:col-span-5">
            <Preview title="Versioned rubrics" caption="Approved versions never change">
              <ul className="divide-y divide-line text-sm">
                <li className="flex items-center justify-between px-4 py-3">
                  <span><span className="font-mono text-xs text-muted">v2</span> <span className="ml-2 font-medium">Smart campus rubric</span></span>
                  <span className="flex items-center gap-1.5 text-xs font-medium text-success-ink"><Lock aria-hidden className="size-3" /> Approved</span>
                </li>
                <li className="flex items-center justify-between px-4 py-3 text-muted">
                  <span><span className="font-mono text-xs">v1</span> <span className="ml-2">Smart campus rubric</span></span>
                  <span className="text-xs">Archived</span>
                </li>
              </ul>
              <div aria-hidden className="flex h-1.5 gap-0.5 px-4 pb-4">
                {[20, 25, 20, 15, 10, 10].map((weight, index) => (
                  <span key={index} style={{ flexGrow: weight }} className={`basis-0 rounded-full ${index % 2 ? "bg-brand-2" : "bg-brand"}`} />
                ))}
              </div>
            </Preview>
            <Preview title="Evidence checks" caption="Quotes are searched in the extracted text">
              <div className="px-4 py-3.5 text-sm">
                <q className="text-ink">The app recognises leaf diseases without an internet connection.</q>
                <p className="mt-2.5 flex items-center gap-1.5 text-xs text-success-ink">
                  <SearchCheck aria-hidden className="size-3.5" /> Found in the document <span className="font-mono text-muted">report.pdf, page 3</span>
                </p>
              </div>
            </Preview>
          </div>

          <Preview className="lg:col-span-12" title="Audit chain" caption="Append-only. Every entry carries the hash of the one before it.">
            <ol className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
              {[["41", "Evaluation completed", "a3f9c1"], ["42", "Verification decided", "7be204"], ["43", "Review finalized", "c51d8e"]].map(([number, action, hash], index) => (
                <li key={number} className="flex flex-1 items-center gap-3">
                  {index > 0 && <ArrowRight aria-hidden className="hidden size-4 shrink-0 text-line-strong sm:block" />}
                  <span className="flex-1 rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-sm">
                    <span className="font-mono text-xs text-muted">#{number}</span> <span className="ml-1 font-medium">{action}</span>
                    <span className="mt-0.5 block font-mono text-[0.6875rem] text-muted">hash {hash}… ← previous</span>
                  </span>
                </li>
              ))}
            </ol>
          </Preview>
        </div>

        <ul className="mt-16 grid border-t border-line sm:grid-cols-2">
          {CAPABILITIES.map(([title, text], index) => (
            <li key={title} className="reveal grid grid-cols-[2.5rem_1fr] gap-x-3 border-b border-line py-5 sm:odd:pr-8 sm:even:border-l sm:even:pl-8">
              <span className="font-mono text-xs leading-6 text-muted">{String(index + 1).padStart(2, "0")}</span>
              <div>
                <h3 className="font-semibold tracking-tight">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-soft">{text}</p>
              </div>
            </li>
          ))}
        </ul>
        <p className="reveal mt-6 font-mono text-xs text-muted">
          Planned, not built yet: Supabase for the database, login and file storage · evaluations with live AI models · public deployment.
        </p>
      </div>
    </section>
  );
}

function Preview({ title, caption, className = "", children }: { title: string; caption: string; className?: string; children: React.ReactNode }) {
  return (
    <figure className={`reveal overflow-hidden rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgb(23_25_29/0.03)] transition-[box-shadow,transform] duration-500 hover:-translate-y-0.5 hover:shadow-[0_16px_40px_rgb(23_25_29/0.07)] ${className}`}>
      <div className="flex items-center gap-1.5 border-b border-line bg-canvas px-4 py-2.5">
        <span aria-hidden className="size-2 rounded-full bg-line-strong" />
        <span aria-hidden className="size-2 rounded-full bg-line-strong" />
        <span className="ml-2 text-xs font-medium text-soft">{title}</span>
      </div>
      {children}
      <figcaption className="border-t border-line px-4 py-2.5 font-mono text-[0.6875rem] text-muted">{caption}</figcaption>
    </figure>
  );
}

// --- 06 Trust and accountability ----------------------------------------------------------------

const TRUST = [
  ["Approved rubric", "Evaluation starts only with an approved rubric version. Approved versions are locked; a change creates a new version."],
  ["Independent evaluations", "Two providers, two separate requests, one identical input package. One evaluator never reviews the other."],
  ["Evidence references", "Each criterion score cites quotes from the documents. An answer with a quote that cannot be found is never used automatically."],
  ["Deterministic verification", "Plain Python rules with exact decimal arithmetic. The limit is inclusive: exactly 5 marks is still eligible."],
  ["Human review", "Flagged cases need an assigned evaluator, new criterion scores and a written justification. Final results cannot be edited."],
  ["Audit history", "Evaluations, decisions and human actions are written to an append-only, hash-chained log."],
];

export function Trust() {
  return (
    <section id="trust" className="scroll-mt-16 border-t border-line bg-surface">
      <div className={`${WIDTH} grid gap-14 py-24 sm:py-32 lg:grid-cols-12 lg:gap-10`}>
        <div className="lg:col-span-4">
          <div className="lg:sticky lg:top-28">
            <SectionIndex number="06" name="Trust and accountability" />
            <h2 className={`reveal mt-8 ${heading}`}>Every score can be traced back.</h2>
            <aside className="reveal mt-10 border-l-2 border-warning pl-4 text-sm leading-relaxed text-soft">
              <p className="font-semibold text-ink">What Dual Lens does not claim</p>
              <p className="mt-2">
                It does not guarantee a correct score. Two agreeing models can both be wrong, and a difference within
                5 marks only means the result is eligible for automatic finalization. Dual Lens supports human judgement;
                it does not replace it.
              </p>
            </aside>
          </div>
        </div>
        <dl className="lg:col-span-7 lg:col-start-6">
          {TRUST.map(([title, text], index) => (
            <div key={title} className="reveal grid gap-2 border-t border-line py-7 last:border-b sm:grid-cols-[14rem_1fr] sm:gap-8">
              <dt className="flex items-baseline gap-3 font-semibold tracking-tight">
                <span className="font-mono text-xs font-normal text-muted">{String(index + 1).padStart(2, "0")}</span>{title}
              </dt>
              <dd className="leading-relaxed text-soft">{text}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

// --- Closing ---------------------------------------------------------------------------------------

export function FinalCta() {
  return (
    <section className="relative overflow-hidden border-t border-line">
      <svg aria-hidden viewBox="0 0 1200 400" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 size-full" fill="none">
        <path className="reveal-draw" pathLength={1} d="M-20 70C380 70 560 210 860 210H1220" stroke="var(--color-eval-a)" strokeOpacity="0.5" strokeWidth="1.25" vectorEffect="non-scaling-stroke" />
        <path className="reveal-draw" pathLength={1} d="M-20 350C380 350 560 210 860 210" stroke="var(--color-eval-b)" strokeOpacity="0.5" strokeWidth="1.25" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className={`${WIDTH} relative py-28 sm:py-36`}>
        <h2 className="reveal max-w-4xl text-[clamp(2.5rem,6vw,5.25rem)] font-semibold leading-[0.98] tracking-[-0.045em]">
          Better Decisions Begin With Better Perspectives<span className="text-brand">.</span>
        </h2>
        <div className="reveal mt-12 flex flex-wrap items-center gap-x-8 gap-y-4">
          <PlatformLink className={`${darkButton} h-12 px-7`}>
            Explore Dual Lens <ArrowRight aria-hidden className="size-4 transition-transform duration-300 group-hover:translate-x-0.5" />
          </PlatformLink>
          <p className="flex items-center gap-2 text-sm text-muted"><Check aria-hidden className="size-4 text-success" /> Access needs an account for your role.</p>
        </div>
      </div>
    </section>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className={`${WIDTH} grid gap-10 py-14 md:grid-cols-12`}>
        <div className="md:col-span-5">
          <Logo />
          <p className="mt-4 text-sm text-soft">Two Perspectives. One Fair Evaluation.</p>
          <p className="mt-6 flex items-center gap-2 text-xs text-muted">
            <SlotMark slot="A" className="size-4 text-[0.5625rem]" /><SlotMark slot="B" className="size-4 text-[0.5625rem]" />
            Evaluator A is always blue, evaluator B always violet.
          </p>
        </div>
        <nav aria-label="Footer" className="grid grid-cols-2 gap-x-8 gap-y-2.5 text-sm md:col-span-4 md:col-start-7">
          {SECTIONS.map((item) => <a key={item.href} href={item.href} className="text-soft transition-colors hover:text-ink">{item.text}</a>)}
        </nav>
        <div className="text-sm md:col-span-2">
          <Link href="/login" className="font-medium text-ink underline-offset-4 hover:underline">Log in</Link>
        </div>
      </div>
      <div className="border-t border-line">
        <p className={`${WIDTH} py-6 font-mono text-[0.6875rem] text-muted`}>© 2026 Dual Lens · Prototype · AI evaluations run in mock mode</p>
      </div>
    </footer>
  );
}
