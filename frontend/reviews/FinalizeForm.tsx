"use client";

import { Lock } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { Alert, Button, Field, fieldBase, inputStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { score, sumScores } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { Evaluation, Review } from "@/types/api";

const MIN_JUSTIFICATION = 30;

/** The human decision. The fields start empty, so nobody just confirms an AI score. */
export function FinalizeForm({ review, onDone }: { review: Review; onDone: () => Promise<void> }) {
  const [scores, setScores] = useState<Record<string, string>>({});
  const [justification, setJustification] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const { busy, error, run } = useAction();
  const requestKey = useRef<string | null>(null); // the same key if the request is sent again
  const { criteria } = review.rubric;
  const filled = criteria.filter((criterion) => scores[criterion.criterion_key]).length;
  const length = justification.trim().length;
  const missing = [
    filled < criteria.length && `${criteria.length - filled} ${criteria.length - filled === 1 ? "score" : "scores"}`,
    length < MIN_JUSTIFICATION && "a justification",
    !confirmed && "your confirmation",
  ].filter(Boolean);
  const aiScore = (evaluation: Evaluation | null, key: string) =>
    score(evaluation?.criterion_scores.find((item) => item.criterion_key === key)?.score);

  function submit(event: FormEvent) {
    event.preventDefault();
    requestKey.current ??= crypto.randomUUID();
    const body = {
      criterion_scores: criteria.map(({ criterion_key }) => ({ criterion_key, score: scores[criterion_key] })),
      justification,
    };
    void run(async () => {
      await api.post(`/reviews/${review.review_id}/finalize`, body, requestKey.current!);
      await onDone();
    });
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <ul className="divide-y divide-line">
        {criteria.map((criterion) => (
          <li key={criterion.criterion_key} className="flex items-center justify-between gap-3 py-2.5 first:pt-0">
            <div className="min-w-0 text-sm">
              <p className="font-medium">{criterion.name}</p>
              <p className="mt-0.5 text-xs tabular-nums text-muted">
                <span className="font-medium text-eval-a">A {aiScore(review.evaluation_a, criterion.criterion_key)}</span>
                <span className="mx-1.5">·</span>
                <span className="font-medium text-eval-b">B {aiScore(review.evaluation_b, criterion.criterion_key)}</span>
                <span className="mx-1.5">·</span>
                max {score(criterion.max_score)}
              </p>
            </div>
            <input
              type="number" min={0} max={Number(criterion.max_score)} step={0.5} required inputMode="decimal"
              aria-label={`Your score for ${criterion.name}`}
              className={`${fieldBase} h-9 w-20 shrink-0 px-2.5 text-right`}
              value={scores[criterion.criterion_key] ?? ""}
              onChange={(event) => setScores({ ...scores, [criterion.criterion_key]: event.target.value })}
            />
          </li>
        ))}
      </ul>
      <p className="flex items-baseline justify-between rounded-lg bg-canvas px-4 py-3">
        <span className="text-sm text-soft">Your total</span>
        <span><span className="text-xl font-semibold tabular-nums">{sumScores(Object.values(scores))}</span> <span className="text-sm text-muted">/ 100</span></span>
      </p>
      <Field label="Justification (required)" hint={`${length} of at least ${MIN_JUSTIFICATION} characters. It is saved in the audit log.`}>
        <textarea className={inputStyle} rows={4} required value={justification}
          placeholder="Why are these the right scores?" onChange={(event) => setJustification(event.target.value)} />
      </Field>
      <label className="flex items-start gap-2.5 text-sm text-soft">
        <input type="checkbox" className="check mt-0.5" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
        I have read the submission and both evaluations. I know that this decision cannot be changed later.
      </label>
      <Alert>{error}</Alert>
      <div>
        <Button type="submit" className="h-10 w-full" busy={busy} disabled={missing.length > 0}>
          {!busy && <Lock aria-hidden className="size-4" />} {busy ? "Saving…" : "Finalize result"}
        </Button>
        {missing.length > 0 && <p className="mt-2 text-center text-xs text-muted">Still missing: {missing.join(", ")}</p>}
      </div>
    </form>
  );
}
