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
  const [observed, setObserved] = useState("");
  const [publicNote, setPublicNote] = useState("");
  const [justification, setJustification] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const { busy, error, run } = useAction();
  const requestKey = useRef<string | null>(null); // the same key if the request is sent again
  const { criteria } = review.rubric;
  const filled = criteria.filter((criterion) => scores[criterion.criterion_key]).length;
  const length = justification.trim().length;
  const invalid = criteria.filter(c => {
    const value = scores[c.criterion_key];
    return value && (!/^\d+(?:\.(?:0+|50*))?$/.test(value) || Number(value) > Number(c.max_score));
  });
  const missing = [
    invalid.length > 0 && "valid scores",
    filled < criteria.length && `${criteria.length - filled} ${criteria.length - filled === 1 ? "score" : "scores"}`,
    length < MIN_JUSTIFICATION && "your reason",
    confirmation.trim() !== "FINAL" && "the word FINAL",
    !confirmed && "your confirmation",
  ].filter(Boolean);
  const aiScore = (evaluation: Evaluation | null, key: string) =>
    score(evaluation?.criterion_scores.find((item) => item.criterion_key === key)?.score);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || missing.length) return;
    requestKey.current ??= crypto.randomUUID();
    const body = {
      criterion_scores: criteria.map(({ criterion_key }) => ({ criterion_key, score: scores[criterion_key] })),
      justification,
      student_feedback: publicNote.trim() || null,
    };
    void run(async () => {
      await api.post(`/reviews/${review.review_id}/finalize`, body, requestKey.current!);
      await onDone();
    });
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-5">
      <p className="text-sm text-soft">Try different scores here before deciding. Only the confirmed decision is saved.</p>
      <ul className="divide-y divide-line">
        {criteria.map((criterion) => (
          <li key={criterion.criterion_key} className="flex items-center justify-between gap-3 py-2.5 first:pt-0">
            <div className="min-w-0 text-sm">
              <p className="font-medium">{criterion.name}</p>
              <p className="mt-0.5 flex flex-wrap gap-2 text-xs tabular-nums text-muted">
                <span className="font-medium text-eval-a-ink">A {aiScore(review.evaluation_a, criterion.criterion_key)}</span>
                <span className="font-medium text-eval-b-ink">B {aiScore(review.evaluation_b, criterion.criterion_key)}</span>
                <span>at most {score(criterion.max_score)}</span>
              </p>
              {invalid.includes(criterion) && <p className="mt-1 text-xs text-warning-ink">Enter 0 to {score(criterion.max_score)} in half-mark steps.</p>}
            </div>
            <input aria-invalid={invalid.includes(criterion)}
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
        <span><span className="text-xl font-semibold tabular-nums" aria-live="polite">{invalid.length ? "–" : sumScores(Object.values(scores))}</span> <span className="text-sm text-muted">of 100</span></span>
      </p>
      <details className="rounded-lg border border-line p-3 text-sm">
        <summary className="font-medium">Demo observations</summary>
        <p className="mt-2 text-soft">Record what you tested and what happened. Add it to your internal reason to keep it with the decision.</p>
        <textarea aria-label="Observation draft" rows={3} maxLength={600} className={`${inputStyle} mt-3`}
          value={observed} onChange={event => setObserved(event.target.value)} />
        <Button size="sm" type="button" look="secondary" disabled={!observed.trim() || justification.length + observed.length + 22 > 5000} onClick={() => {
          setJustification([justification.trim(), `Demo observation — ${observed.trim()}`].filter(Boolean).join("\n"));
          setObserved("");
        }}>Add to internal reason</Button>
      </details>
      <Field label="Your reason" hint={`${length} of at least ${MIN_JUSTIFICATION} characters. For internal review only.`}>
        <textarea maxLength={5000} className={inputStyle} rows={4} required value={justification}
          placeholder="Why are these the right scores?" onChange={(event) => setJustification(event.target.value)} />
      </Field>
      <Field label="Feedback for the team (optional)" hint="Shared after results are released. The internal reason remains private.">
        <textarea className={inputStyle} rows={3} maxLength={1200} value={publicNote}
          placeholder="One specific improvement for the team" onChange={event => setPublicNote(event.target.value)} />
      </Field>
      <label className="flex items-start gap-2.5 text-sm text-soft">
        <input type="checkbox" className="check mt-0.5" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />
        I have read the project and both evaluations. I know that this decision cannot be changed later.
      </label>
      {confirmed && <Field label="Type FINAL to lock these marks">
        <input autoComplete="off" value={confirmation} onChange={event => setConfirmation(event.target.value)}
          className={inputStyle} />
      </Field>}
      <Alert>{error}</Alert>
      <div>
        <Button type="submit" className="h-10 w-full" busy={busy} disabled={missing.length > 0}>
          {!busy && <Lock aria-hidden className="size-4" />} {busy ? "Saving…" : "Save final decision"}
        </Button>
        {missing.length > 0 && <p className="mt-2 text-center text-xs text-muted">Still missing: {missing.join(", ")}</p>}
      </div>
    </form>
  );
}
