import { Lock, ShieldCheck, UserCheck } from "lucide-react";
import { Card } from "@/components/ui";
import { dateTime, policyText, score } from "@/lib/format";
import type { FinalCriterion, FinalResult } from "@/types/api";

/** The one locked result of a submission, and where it came from. */
export function FinalResultCard({ final, criteria, reviewer, justification }: {
  final: FinalResult;
  criteria: FinalCriterion[];
  reviewer: string | null;
  justification: string | null;
}) {
  const human = final.source === "manual";
  const Icon = human ? UserCheck : ShieldCheck;
  return (
    <Card title="Final result" actions={<Lock aria-hidden className="size-4 text-muted" />}>
      <p className="flex items-baseline gap-1">
        <span className="text-[2.5rem] font-semibold leading-none tracking-tight tabular-nums">{final.display_score}</span>
        <span className="text-sm text-muted">/ 100</span>
      </p>
      <p className={`mt-3 inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium ${human ? "bg-eval-b-bg text-brand-2-ink" : "bg-success-bg text-success-ink"}`}>
        <Icon aria-hidden className="size-3.5" />
        {human ? `Human decision by ${reviewer ?? "an evaluator"}` : `Automatic · ${policyText(final.aggregation_method).replace("Final score: ", "")}`}
      </p>
      <p className="mt-2 text-xs text-muted">Finalized {dateTime(final.finalized_at)}</p>
      {criteria.length > 0 && (
        <dl className="mt-5 divide-y divide-line border-t border-line text-sm">
          {criteria.map((item) => (
            <div key={item.criterion_key} className="flex justify-between gap-4 py-2">
              <dt className="text-soft">{item.name}</dt>
              <dd className="font-medium tabular-nums">{score(item.final_score)} <span className="font-normal text-muted">/ {score(item.max_score)}</span></dd>
            </div>
          ))}
        </dl>
      )}
      {justification && (
        <div className="mt-4 rounded-lg bg-canvas p-3 text-sm">
          <p className="text-xs font-medium text-muted">Justification</p>
          <p className="mt-1 whitespace-pre-wrap break-words text-soft">{justification}</p>
        </div>
      )}
    </Card>
  );
}
