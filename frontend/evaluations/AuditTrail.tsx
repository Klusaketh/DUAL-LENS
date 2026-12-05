import { Bot, FileCheck2, Lock, ShieldCheck, UserCheck, type LucideIcon } from "lucide-react";
import { Card } from "@/components/ui";
import { dateTime, reasonText, score, statusText } from "@/lib/format";
import type { Evaluation, FinalResult, Submission, Verification } from "@/types/api";

interface Event {
  icon: LucideIcon;
  who: "Team" | "AI" | "Automatic" | "Human";
  title: string;
  text: string;
  time: string | null;
}

const WHO_STYLES = {
  Team: "bg-subtle text-soft",
  AI: "bg-accent text-brand-ink",
  Automatic: "bg-success-bg text-success-ink",
  Human: "bg-eval-b-bg text-brand-2-ink",
};

function evaluatorEvent(slot: "A" | "B", evaluation: Evaluation | null): Event[] {
  if (!evaluation) return [];
  const total = evaluation.calculated_total === null ? "" : `, total ${score(evaluation.calculated_total)}`;
  return [{ icon: Bot, who: "AI", title: `Evaluator ${slot} answered`, text: `${statusText(evaluation.status)}${total}`, time: evaluation.completed_at }];
}

/**
 * What happened to this project, from the stored records. Automatic steps and human decisions are
 * labelled, so nobody mixes them up. The original AI results always stay.
 */
export function AuditTrail({ submission, evaluationA, evaluationB, verification, final, reviewer }: {
  submission: Submission;
  evaluationA: Evaluation | null;
  evaluationB: Evaluation | null;
  verification: Verification | null;
  final: FinalResult | null;
  reviewer: string | null;
}) {
  const evaluations = [...evaluatorEvent("A", evaluationA), ...evaluatorEvent("B", evaluationB)]
    .sort((x, y) => (x.time ?? "").localeCompare(y.time ?? ""));
  const events: Event[] = [
    ...(submission.submitted_at
      ? [{ icon: FileCheck2, who: "Team" as const, title: "Project submitted", text: submission.team_name, time: submission.submitted_at }]
      : []),
    ...evaluations,
    ...(verification
      ? [{
          icon: ShieldCheck,
          who: "Automatic" as const,
          title: "Verification engine decided",
          text: verification.decision === "auto_finalize_eligible"
            ? `Difference ${score(verification.difference)}: automatic result allowed`
            : `Human review required: ${verification.reasons.map(reasonText).join(", ")}`,
          time: null,
        }]
      : []),
    ...(final
      ? [{
          icon: final.source === "manual" ? UserCheck : Lock,
          who: final.source === "manual" ? ("Human" as const) : ("Automatic" as const),
          title: final.source === "manual" ? `${reviewer ?? "A human evaluator"} finalized the result` : "Result finalized automatically",
          text: `Final score ${final.display_score}. The result is locked.`,
          time: final.finalized_at,
        }]
      : []),
  ];
  return (
    <Card title="Audit trail" description="AI results are never changed, not even by a human decision.">
      {events.length === 0 && <p className="text-sm text-muted">Nothing has happened yet.</p>}
      <ol className="relative space-y-5 before:absolute before:inset-y-3 before:left-[0.9375rem] before:w-px before:bg-line">
        {events.map((event) => (
          <li key={event.title} className="relative flex gap-3 text-sm">
            <span className="relative flex size-8 shrink-0 items-center justify-center rounded-full border border-line bg-surface">
              <event.icon aria-hidden className="size-4 text-muted" />
            </span>
            <div className="min-w-0 pt-0.5">
              <p className="flex flex-wrap items-center gap-2 font-medium">
                {event.title}
                <span className={`rounded px-1.5 py-px text-[0.6875rem] font-medium ${WHO_STYLES[event.who]}`}>{event.who}</span>
              </p>
              <p className="mt-0.5 break-words text-soft">{event.text}</p>
              {event.time && <p className="mt-0.5 text-xs text-muted">{dateTime(event.time)}</p>}
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}
