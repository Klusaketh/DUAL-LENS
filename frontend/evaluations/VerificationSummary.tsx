"use client";

import { CircleDashed, LoaderCircle, ShieldCheck, TriangleAlert, UserCheck, type LucideIcon } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { Alert, Skeleton, SlotMark } from "@/components/ui";
import { deriveProgress, type Progress, type Side } from "@/evaluations/progress";
import { COMPANIES, dateTime, policyText, providerName, reasonText, score } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { EvaluationJob, Verification } from "@/types/api";

const isActive = (job: EvaluationJob | undefined) => job?.status === "queued" || job?.status === "running";

/**
 * The compact result of the automatic verification for one submission. While an evaluation runs,
 * it asks the server again and again, and shows each evaluator as soon as it has finished.
 */
export function VerificationSummary({ submissionId, waitForStart = false, onSettled }: {
  submissionId: string;
  /** Keep asking while there is no run yet, because it may start at any moment. */
  waitForStart?: boolean;
  onSettled?: () => void;
}) {
  const runs = useApi<{ items: EvaluationJob[] }>(`/submissions/${submissionId}/evaluations`, ({ items }) =>
    isActive(items.at(-1)) ? 1000 : waitForStart && items.length === 0,
  );
  const job = runs.data?.items.at(-1);
  const { data: verification, error } = useApi<Verification>(
    job?.status === "completed" ? `/submissions/${submissionId}/verification` : null,
  );

  // Tell the page once, when a run that we watched has ended.
  const watched = useRef(false);
  useEffect(() => {
    if (isActive(job)) watched.current = true;
    else if (watched.current && verification) {
      watched.current = false;
      onSettled?.();
    }
  }, [job, verification, onSettled]);

  if (!runs.data) return runs.error ? <Alert>{runs.error}</Alert> : <Skeleton className="h-44" />;
  return (
    <>
      <Alert>{runs.error ?? error}</Alert>
      <SummaryCard progress={deriveProgress(job, verification)} />
    </>
  );
}

function SummaryCard({ progress }: { progress: Progress }) {
  const { a, b, difference, threshold, reasons } = progress;
  // The sign only repeats what the engine stored: ">" when it flagged the difference, "≤" otherwise.
  const sign = difference === null ? null : reasons.includes("SCORE_DIFFERENCE_EXCEEDS_THRESHOLD") ? ">" : "≤";
  return (
    <section aria-label="Automatic verification" className="rounded-xl border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3">
        <h2 className="font-mono text-[0.6875rem] font-medium uppercase tracking-[0.12em] text-ink">Automatic verification</h2>
        <p className="font-mono text-[0.6875rem] text-muted">deterministic rule engine · no AI decides the result</p>
      </div>
      <div className="flex flex-wrap items-start gap-x-5 gap-y-6 px-5 py-6 sm:gap-x-7">
        <Total slot="A" side={a} />
        <Operator symbol="−" />
        <Total slot="B" side={b} />
        <Operator symbol="=" />
        <Term name="Difference" note={difference ? "calculated by the server" : "after both results"}>
          {difference ? <>|{score(difference)}|</> : "–"}
        </Term>
        <Operator symbol={sign ?? "?"} tone={sign === ">" ? "text-warning" : sign === "≤" ? "text-success" : undefined} />
        <Term name="Allowed difference" note="inclusive">{threshold ? score(threshold) : "5"}</Term>
      </div>
      <Outcome progress={progress} />
    </section>
  );
}

function Operator({ symbol, tone = "text-line-strong" }: { symbol: string; tone?: string }) {
  return <span aria-hidden className={`hidden pt-6 font-mono text-[1.75rem] leading-none sm:block ${tone}`}>{symbol}</span>;
}

function Total({ slot, side }: { slot: "A" | "B"; side: Side }) {
  const share = side.total ? Math.min(100, Number(side.total)) : 0;
  return (
    <div className="w-[calc(50%-0.75rem)] min-w-0 sm:w-40">
      <p className="flex items-center gap-2 text-[0.8125rem] font-medium text-muted">
        <SlotMark slot={slot} className="size-5 text-[0.6875rem]" />
        Evaluator {slot}
      </p>
      <div className="mt-2 flex h-9 items-baseline gap-1">
        {side.total ? (
          <>
            <span className="text-[2.25rem] font-semibold leading-none tracking-tight tabular-nums">{score(side.total)}</span>
            <span className="text-sm text-muted">/ 100</span>
          </>
        ) : (
          <SideState side={side} />
        )}
      </div>
      <span aria-hidden className="mt-2.5 block h-1 overflow-hidden rounded-full bg-subtle">
        <span className={`block h-full rounded-full transition-[width] duration-700 ease-out ${slot === "A" ? "bg-eval-a" : "bg-eval-b"}`}
          style={{ width: `${share}%` }} />
      </span>
      <p className="mt-1.5 truncate font-mono text-[0.6875rem] text-muted" title={side.model ?? undefined}>
        {side.provider ? providerName(side.provider) : COMPANIES[slot]}{side.model && ` · ${side.model}`}
      </p>
    </div>
  );
}

function SideState({ side }: { side: Side }) {
  const states: Record<Side["status"], [string, string]> = {
    waiting: ["Not started", "text-muted"],
    running: ["Evaluating…", "text-brand"],
    valid: ["No total", "text-muted"],
    invalid: ["Invalid output", "text-danger-ink"],
    failed: ["Failed", "text-danger-ink"],
  };
  const [text, colour] = states[side.status];
  return (
    <span className={`flex items-center gap-1.5 self-center text-sm font-medium ${colour}`}>
      {side.status === "running" && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {text}
    </span>
  );
}

function Term({ name, note, children }: { name: string; note: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[0.8125rem] font-medium text-muted">{name}</p>
      <p className="mt-2 flex h-9 items-baseline text-[2.25rem] font-semibold leading-none tracking-tight tabular-nums">{children}</p>
      <p className="mt-[1.125rem] font-mono text-[0.6875rem] text-muted">{note}</p>
    </div>
  );
}

/** One sentence with the decision of the engine, in the colour of its meaning. */
function Outcome({ progress }: { progress: Progress }) {
  const { phase, reasons, final } = progress;
  const finalText = final && (
    <> Final score <strong className="font-semibold tabular-nums">{final.display_score}</strong>
      {" · "}{final.source === "manual" ? "decided by a human" : policyText(final.aggregation_method).replace("Final score: ", "")}
      {" · "}{dateTime(final.finalized_at)}</>
  );
  const rows: Record<Progress["phase"], { icon: LucideIcon; tone: string; title: string; text?: ReactNode; spin?: boolean }> = {
    idle: { icon: CircleDashed, tone: "bg-canvas text-soft", title: "Not evaluated yet", text: "The verification runs after both evaluators have answered." },
    processing: { icon: LoaderCircle, spin: true, tone: "bg-accent text-brand-ink", title: "Evaluating", text: "Both evaluators work independently on the same frozen input." },
    comparing: { icon: LoaderCircle, spin: true, tone: "bg-accent text-brand-ink", title: "Comparing both results", text: "The rule engine checks both answers." },
    verified: { icon: ShieldCheck, tone: "bg-success-bg text-success-ink", title: "Eligible for automatic finalization", text: finalText },
    review: {
      icon: final?.source === "manual" ? UserCheck : TriangleAlert,
      tone: final ? "bg-success-bg text-success-ink" : "bg-warning-bg text-warning-ink",
      title: final ? "Finalized after human review" : "Human review required",
      text: final ? finalText : `${reasons.map(reasonText).join(". ")}.`,
    },
    failed: { icon: TriangleAlert, tone: "bg-danger-bg text-danger-ink", title: "The evaluation run failed", text: "No usable result. A human evaluator must decide." },
  };
  const { icon: Icon, tone, title, text, spin } = rows[phase];
  return (
    <p role="status" className={`flex flex-wrap items-center gap-x-2 gap-y-1 rounded-b-xl border-t border-line px-5 py-3.5 text-sm ${tone}`}>
      <Icon aria-hidden className={`size-4 shrink-0 ${spin ? "animate-spin" : ""}`} />
      <span className="font-semibold">{title}.</span>
      {text && <span className="text-[0.8125rem] opacity-90">{text}</span>}
    </p>
  );
}
