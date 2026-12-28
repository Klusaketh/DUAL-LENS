"use client";

import { CircleDashed, LoaderCircle, ShieldCheck, TriangleAlert, UserCheck, type LucideIcon } from "lucide-react";
import { useEffect, useRef } from "react";
import { Lenses, type LensPair } from "@/components/Lenses";
import { Alert, Skeleton, SlotMark } from "@/components/ui";
import { tooFarApart } from "@/dashboard/ScoreCells";
import { deriveProgress, type Progress, type Side } from "@/evaluations/progress";
import { COMPANIES, providerName, reasonText, score, secretsText } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { EvaluationJob, RedactionSummary, Verification } from "@/types/api";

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
      <RemovedSecrets summary={job?.redaction_summary} />
      <SummaryCard progress={deriveProgress(job, verification)} />
    </>
  );
}

/** The team has to change such a password or key, because it stands in a document that people can open. */
function RemovedSecrets({ summary }: { summary: RedactionSummary | undefined }) {
  const found = secretsText(summary?.secrets);
  if (!found) return null;
  const one = Object.values(summary?.secrets ?? {}).reduce((sum, count) => sum + count, 0) === 1;
  return (
    <Alert look="warning">
      <p className="font-medium">The project contains {found}. The evaluators did not receive {one ? "it" : "them"}.</p>
      <p className="mt-1">
        Tell the team to replace {one ? "it, because it is" : "them, because they are"} still in the original files
        {summary?.sources?.length ? `: ${summary.sources.join(", ")}` : ""}.
      </p>
    </Alert>
  );
}

function SummaryCard({ progress }: { progress: Progress }) {
  const { a, b, difference, threshold, reasons, phase, final } = progress;
  const apart = tooFarApart({ reasons });
  const running = phase === "processing" || phase === "comparing";
  const pair: LensPair = {
    difference,
    within: difference !== null && !apart,
    missing: [...(a.total ? [] : ["A" as const]), ...(b.total ? [] : ["B" as const])],
    person: final?.source === "manual" ? "decided" : phase === "review" ? "waiting" : null,
  };
  return (
    <section aria-label="Automatic verification" className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
      <div className="grid grid-cols-2 items-center gap-x-6 gap-y-6 px-5 py-7 sm:px-8 lg:grid-cols-[1fr_auto_1fr]">
        <Total slot="A" side={a} />
        <div className="order-last col-span-2 flex flex-col items-center gap-4 lg:order-none lg:col-span-1">
          <Lenses pair={pair} radius={54} className={`h-auto w-[min(100%,15rem)] ${running ? "animate-pulse" : ""}`} />
          <p className="text-center text-sm text-soft">
            {difference ? (
              <>
                <span className={`text-lg font-semibold tabular-nums ${apart ? "text-warning-ink" : "text-ink"}`}>{marks(difference)} apart</span>
                <br />The limit is {score(threshold) === "–" ? "5" : score(threshold)} marks, and exactly {score(threshold) === "–" ? "5" : score(threshold)} still counts.
              </>
            ) : running ? "The lenses move to their distance when both totals are here." : "Two valid totals are needed for a comparison."}
          </p>
        </div>
        <Total slot="B" side={b} />
      </div>
      <Outcome progress={progress} />
    </section>
  );
}

const marks = (value: string) => `${score(value)} ${score(value) === "1" ? "mark" : "marks"}`;

function Total({ slot, side }: { slot: "A" | "B"; side: Side }) {
  return (
    <div className={`min-w-0 ${slot === "B" ? "text-right" : ""}`}>
      <p className={`flex items-center gap-2.5 text-sm font-medium text-soft ${slot === "B" ? "flex-row-reverse" : ""}`}>
        <SlotMark slot={slot} /> Evaluator {slot}
      </p>
      <p className={`mt-3 flex min-h-14 items-baseline gap-1.5 ${slot === "B" ? "justify-end" : ""}`}>
        {side.total ? (
          <>
            <span className="text-[2.75rem] font-semibold leading-none tracking-[-0.045em] tabular-nums sm:text-[3.5rem]">{score(side.total)}</span>
            <span className="whitespace-nowrap text-sm text-muted">of 100</span>
          </>
        ) : (
          <SideState side={side} />
        )}
      </p>
      <p className="mt-2 text-[0.8125rem] text-muted">{side.provider ? providerName(side.provider) : COMPANIES[slot]}</p>
      {side.model && <p className="truncate font-mono text-xs text-muted" title={side.model}>{side.model}</p>}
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

/** The decision of the engine in one sentence, and the final score when there is one. */
function Outcome({ progress }: { progress: Progress }) {
  const { phase, reasons, final } = progress;
  const why = `${reasons.map(reasonText).join(". ")}.`;
  const rows: Record<Progress["phase"], { icon: LucideIcon; tone: string; title: string; text: string; spin?: boolean }> = {
    idle: { icon: CircleDashed, tone: "bg-canvas text-soft", title: "Not evaluated yet", text: "The comparison runs after both evaluators have answered." },
    processing: { icon: LoaderCircle, spin: true, tone: "bg-accent text-brand-ink", title: "Evaluating", text: "Both evaluators read the same frozen input. Neither sees the other." },
    comparing: { icon: LoaderCircle, spin: true, tone: "bg-accent text-brand-ink", title: "Comparing both results", text: "Fixed rules check both answers." },
    verified: { icon: ShieldCheck, tone: "bg-success-bg text-success-ink", title: "Finalized by the 5-mark rule", text: "The final score is the mean of both totals. No AI took this decision." },
    review: final
      ? { icon: UserCheck, tone: "bg-human-bg text-human", title: "Decided by a judge", text: `Why a judge: ${why}` }
      : { icon: UserCheck, tone: "bg-warning-bg text-warning-ink", title: "A judge decides", text: why },
    failed: { icon: TriangleAlert, tone: "bg-danger-bg text-danger-ink", title: "The evaluation did not finish", text: "There is no usable result, so a judge has to decide." },
  };
  const { icon: Icon, tone, title, text, spin } = rows[phase];
  return (
    <div role="status" className={`flex flex-wrap items-center justify-between gap-x-8 gap-y-3 border-t border-line px-5 py-4 sm:px-8 ${tone}`}>
      <div className="flex min-w-0 flex-1 basis-72 items-start gap-3">
        <Icon aria-hidden className={`mt-0.5 size-5 shrink-0 ${spin ? "animate-spin" : ""}`} />
        <div><p className="font-semibold">{title}</p><p className="mt-0.5 text-sm">{text}</p></div>
      </div>
      {final && (
        <p className="flex items-baseline gap-2.5">
          <span className="text-sm">Final score</span>
          <span className="text-[2rem] font-semibold leading-none tracking-[-0.03em] tabular-nums">{final.display_score}</span>
        </p>
      )}
    </div>
  );
}
