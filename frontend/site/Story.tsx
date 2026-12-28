import { ArrowRight, Lock, SearchCheck, UserCheck } from "lucide-react";
import Link from "next/link";
import { Brand } from "@/components/Logo";
import { SECTIONS, WIDTH } from "@/site/nav";
import { PlatformLink } from "@/site/PlatformLink";
import { Rings } from "@/components/Rings";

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
          <h2 className={heading}>Different projects need a consistent standard.</h2>
        </div>
        <ul className="lg:col-span-6 lg:col-start-7">
          {DIFFICULTIES.map(([title, text]) => (
            <li key={title} className="border-t border-line py-7 first:border-t-0 first:pt-0">
              <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
              <p className="mt-2 leading-relaxed text-soft">{text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

// --- 02 The approach ----------------------------------------------------------------------------

export function Approach() {
  return (
    <section id="approach" className="scroll-mt-16 bg-frame text-white">
      <div className={`${WIDTH} py-24 sm:py-32`}>
        <h2 className="max-w-4xl text-[clamp(2.25rem,5vw,4rem)] font-semibold leading-[1.02] tracking-[-0.04em]">
          When does a judge step in?
        </h2>
        <div className="mt-20">
          <ApproachRow glyph={<ParallelGlyph />} title="Independent evaluation"
            text="Each evaluator receives the same evidence in a separate request. Neither sees the other’s answer." />
          <ApproachRow glyph={<span className="font-mono text-xl tracking-tight text-white">|A − B| ≤ 5</span>} title="Deterministic verification"
            text="Plain Python, no AI. Both answers are validated, every total is recalculated on the server and the absolute difference is compared with the limit." />
          <ApproachRow glyph={<HumanGlyph />} title="Human oversight"
            text="A difference above 5 marks, or an invalid or incomplete result, goes to an assigned judge, who must write a reason. The AI results stay stored unchanged." />
        </div>
      </div>
    </section>
  );
}

function ApproachRow({ glyph, title, text }: { glyph: React.ReactNode; title: string; text: string }) {
  return (
    <div className="grid gap-6 border-t border-white/15 py-9 md:grid-cols-12 md:gap-10">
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
      <path d="M6 12H194" stroke="#7f9cff" strokeWidth="1.5" />
      <path d="M6 28H194" stroke="#e58ad3" strokeWidth="1.5" />
      {[[6, 12, "#7f9cff"], [194, 12, "#7f9cff"], [6, 28, "#e58ad3"], [194, 28, "#e58ad3"]].map(([x, y, colour]) => (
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
  ["Hackathon management", "Deadlines, teams, judges by invitation, and one clear next step at every moment."],
  ["Project submissions", "PDF, DOCX and PPTX documents, and code from a public GitHub repository, read once and never run."],
  ["Versioned rubrics", "Criteria with maximum marks. An approved version is locked."],
  ["Independent AI evaluation", "Each evaluator scores the same evidence separately. Demo mode uses scripted scores."],
  ["Score verification", "Validation, server-side totals and the inclusive 5-mark limit."],
  ["Judge workspace", "Both results, slides and code side by side. Team names stay hidden."],
  ["Evidence and feedback", "Feedback for every criterion, with quotes checked against the documents."],
  ["Results and records", "Ranking, certificates, appeals, CSV export and a log that cannot be changed."],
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
            <h2 className={heading}>What the platform does today.</h2>
          </div>
          <p className="max-w-xl self-end leading-relaxed text-soft lg:col-span-6 lg:col-start-7">
            Everything here is built and tested with scripted AI answers. The connection to the real AI models is ready,
            but it has not been tested with live models yet.
          </p>
        </div>

        <div className="mt-16 grid gap-5 lg:grid-cols-12">
          <Preview className="lg:col-span-7" title="Comparison workspace" caption="Example data">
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
                  <span key={index} style={{ flexGrow: weight }} className="basis-0 rounded-full bg-ink/70" />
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
                    <span className="mt-0.5 block font-mono text-[0.6875rem] text-muted">hash {hash}…, linked to the one before</span>
                  </span>
                </li>
              ))}
            </ol>
          </Preview>
        </div>

        <ul className="mt-16 grid border-t border-line sm:grid-cols-2">
          {CAPABILITIES.map(([title, text]) => (
            <li key={title} className="border-b border-line py-5 sm:odd:pr-8 sm:even:border-l sm:even:pl-8">
              <h3 className="font-semibold tracking-tight">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-soft">{text}</p>
            </li>
          ))}
        </ul>
        <p className="mt-6 text-sm text-muted">
          Still to be tested with real services: live AI models, hosted accounts and a public server.
        </p>
      </div>
    </section>
  );
}

function Preview({ title, caption, className = "", children }: { title: string; caption: string; className?: string; children: React.ReactNode }) {
  return (
    <figure className={`overflow-hidden rounded-xl border border-line bg-surface shadow-[0_1px_2px_rgb(23_25_29/0.03)] ${className}`}>
      <div className="flex items-center gap-1.5 border-b border-line bg-canvas px-4 py-2.5">
        <span className="text-[0.8125rem] font-medium">{title}</span>
      </div>
      {children}
      <figcaption className="border-t border-line px-4 py-2.5 text-xs text-muted">{caption}</figcaption>
    </figure>
  );
}

// --- 06 Trust and accountability ----------------------------------------------------------------

const TRUST = [
  ["Approved rubric", "Evaluation starts only with an approved rubric version. Approved versions are locked; a change creates a new version."],
  ["Independent evaluations", "Two providers, two separate requests, one identical input package. One evaluator never reviews the other."],
  ["Evidence references", "Each criterion score cites quotes from the documents. An answer with a quote that cannot be found is never used automatically."],
  ["Deterministic verification", "Plain Python rules with exact decimal arithmetic. The limit is inclusive: exactly 5 marks is still eligible."],
  ["A judge when needed", "A judge gives own scores for every criterion and a written reason. Final results cannot be edited."],
  ["Audit history", "Evaluations, decisions and human actions are written to an append-only, hash-chained log."],
];

export function Trust() {
  return (
    <section id="trust" className="scroll-mt-16 border-t border-line bg-surface">
      <div className={`${WIDTH} grid gap-14 py-24 sm:py-32 lg:grid-cols-12 lg:gap-10`}>
        <div className="lg:col-span-4">
          <div className="lg:sticky lg:top-28">
            <h2 className={heading}>Every score can be traced back.</h2>
            <aside className="mt-10 border-l-2 border-warning pl-4 text-sm leading-relaxed text-soft">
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
          {TRUST.map(([title, text]) => (
            <div key={title} className="grid gap-2 border-t border-line py-7 last:border-b sm:grid-cols-[14rem_1fr] sm:gap-8">
              <dt className="font-semibold tracking-tight">{title}</dt>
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
    <section className="on-frame relative overflow-hidden bg-frame text-frame-ink">
      <Rings distance={150} count={34} gap={9} strokeWidth={1} className="absolute left-1/2 top-1/2 hidden w-[46rem] max-w-none -translate-y-1/2 translate-x-[8%] md:block" />
      <div className={`${WIDTH} relative py-24 sm:py-32`}>
        <h2 className="max-w-[34rem] text-balance text-[clamp(2.25rem,4.6vw,3.75rem)] font-semibold leading-[1.02] tracking-[-0.045em]">
          Better decisions begin with better perspectives.
        </h2>
        <PlatformLink className="mt-10 inline-flex h-11 items-center rounded-lg bg-frame-ink px-6 text-sm font-medium text-frame transition-colors hover:bg-white" signedIn="Open dashboard">
          Log in
        </PlatformLink>
      </div>
    </section>
  );
}

export function SiteFooter() {
  return (
    <footer className="bg-frame text-frame-soft">
      <div className={`${WIDTH} flex flex-wrap items-start justify-between gap-x-16 gap-y-8 border-t border-frame-line py-12`}>
        <div className="max-w-sm">
          <div className="text-frame-ink"><Brand /></div>
          <p className="mt-4 text-sm leading-relaxed">AI scores support human judgement. They do not replace it, and two evaluators that agree can still both be wrong.</p>
          <div className="mt-7 flex flex-wrap items-center gap-x-4 gap-y-3 text-sm">
            A project of Team Deep Spark
          </div>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-7 gap-y-2.5 text-sm">
          {SECTIONS.map((item) => <a key={item.href} href={item.href} className="transition-colors hover:text-frame-ink">{item.text}</a>)}
          <Link href="/privacy" className="transition-colors hover:text-frame-ink">Privacy</Link>
        </nav>
      </div>
    </footer>
  );
}
