import { CircleAlert, Lightbulb, Minus, Plus, SearchCheck, SearchX, type LucideIcon } from "lucide-react";
import { Alert, Badge, SlotMark } from "@/components/ui";
import { COMPANIES, providerName, score } from "@/lib/format";
import type { Evaluation } from "@/types/api";

const BARS = { A: "bg-eval-a", B: "bg-eval-b", C: "bg-eval-c" };
const TOPS = { A: "border-t-eval-a", B: "border-t-eval-b", C: "border-t-eval-c" };

/** Everything one evaluator has answered. The panel of the other evaluator stands next to it. */
export function EvaluatorPanel({ slot, evaluation, companyName }: {
  slot: "A" | "B" | "C";
  evaluation: Evaluation | null;
  /** For evaluator C: the company the server is configured with, if it says. */
  companyName?: string | null;
}) {
  const company = slot === "C" ? companyName || COMPANIES.C : evaluation ? providerName(evaluation.provider) : COMPANIES[slot];
  const quotes = evaluation?.criterion_scores.flatMap((item) => item.evidence) ?? [];
  const found = quotes.filter((item) => item.is_verified).length;
  return (
    <section aria-label={`Evaluator ${slot}`} className={`min-w-0 overflow-hidden rounded-xl border border-line bg-surface shadow-card border-t-2 ${TOPS[slot]}`}>
      <header className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div className="flex min-w-0 items-center gap-3">
          <SlotMark slot={slot} className="size-8 text-sm" />
          <div className="min-w-0">
            <h3 className="text-[0.9375rem] font-semibold">
              Evaluator {slot} <span className="font-normal text-muted">· {company}</span>
            </h3>
            <p className="truncate font-mono text-xs text-muted" title={evaluation?.model_id}>
              {evaluation ? evaluation.model_id : "No evaluation"}
            </p>
          </div>
        </div>
        {evaluation && <Badge status={evaluation.status} />}
      </header>

      {slot === "C" && (
        <p className="border-b border-line bg-eval-c-bg/60 px-5 py-2.5 text-xs text-eval-c">
          Advisory third opinion. It was asked only after the decision went to a human, read the same documents,
          never saw A or B, and does not count towards any score.
        </p>
      )}
      {!evaluation && <p className="px-5 py-6 text-sm text-muted">This evaluator has no result for this submission.</p>}
      {evaluation && (
        <div className="space-y-5 p-5">
          <div>
            <p className="flex items-baseline gap-1">
              <span className="text-[2rem] font-semibold leading-none tracking-tight tabular-nums">{score(evaluation.calculated_total)}</span>
              <span className="text-sm text-muted">/ 100</span>
            </p>
            <p className="mt-1.5 text-xs text-muted">
              Total added up by the server
              {evaluation.latency_ms !== null && ` · answered in ${(evaluation.latency_ms / 1000).toFixed(1)} s`}
            </p>
          </div>

          {evaluation.error_message && (
            <Alert>{evaluation.error_message} ({evaluation.error_code}, {evaluation.retry_count} retries)</Alert>
          )}
          {evaluation.validation_errors.length > 0 && (
            <Alert>
              <p className="font-medium">This answer failed the checks and was not used automatically.</p>
              <ul className="mt-1 space-y-0.5">
                {evaluation.validation_errors.map((problem, index) => (
                  <li key={index}>{problem.message} <code className="text-xs opacity-80">{problem.code}, {problem.field}</code></li>
                ))}
              </ul>
            </Alert>
          )}

          {evaluation.criterion_scores.length > 0 && (
            <dl className="space-y-2.5">
              {evaluation.criterion_scores.map((item) => (
                <div key={item.criterion_key} className="text-sm">
                  <div className="flex justify-between gap-3">
                    <dt className="truncate text-soft">{item.criterion_name}</dt>
                    <dd className="shrink-0 font-medium tabular-nums">{score(item.score)} <span className="font-normal text-muted">/ {score(item.max_score)}</span></dd>
                  </div>
                  <dd aria-hidden className="mt-1 h-1 overflow-hidden rounded-full bg-subtle">
                    <span className={`block h-full rounded-full ${BARS[slot]}`}
                      style={{ width: `${Math.min(100, (Number(item.score) / Number(item.max_score)) * 100)}%` }} />
                  </dd>
                </div>
              ))}
            </dl>
          )}

          {quotes.length > 0 && (
            <p className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg bg-canvas px-3 py-2 text-xs text-soft">
              <span className="font-medium text-ink">{quotes.length} evidence {quotes.length === 1 ? "quote" : "quotes"}</span>
              <span className="flex items-center gap-1"><SearchCheck aria-hidden className="size-3.5 text-success" /> {found} found in the documents</span>
              {quotes.length > found && (
                <span className="flex items-center gap-1 text-danger-ink"><SearchX aria-hidden className="size-3.5" /> {quotes.length - found} not found</span>
              )}
            </p>
          )}

          <Remarks icon={Plus} title="Strengths" items={evaluation.strengths} />
          <Remarks icon={Minus} title="Weaknesses" items={evaluation.weaknesses} />
          {(evaluation.recommendations.length > 0 || evaluation.limitations.length > 0) && (
            <details className="group">
              <summary className="text-sm font-medium text-brand hover:underline">Recommendations and limitations</summary>
              <div className="mt-3 space-y-4">
                <Remarks icon={Lightbulb} title="Recommendations" items={evaluation.recommendations} />
                <Remarks icon={CircleAlert} title="Limitations" items={evaluation.limitations} />
              </div>
            </details>
          )}
          <p className="text-xs text-muted">Feedback texts are AI-generated.</p>
        </div>
      )}
    </section>
  );
}

function Remarks({ icon: Icon, title, items }: { icon: LucideIcon; title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h4 className="text-[0.8125rem] font-semibold">{title}</h4>
      <ul className="mt-1.5 space-y-1.5 text-sm text-soft">
        {items.map((text, index) => (
          <li key={index} className="flex gap-2">
            <Icon aria-hidden className="mt-[0.1875rem] size-3.5 shrink-0 text-muted" />
            <span className="min-w-0 break-words">{text}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
