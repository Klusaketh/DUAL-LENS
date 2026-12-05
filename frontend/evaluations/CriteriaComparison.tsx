"use client";

import { ChevronDown, TriangleAlert } from "lucide-react";
import { Fragment, useMemo, useState } from "react";
import { Button, SlotMark } from "@/components/ui";
import { EvidenceButton, EvidenceViewer, type EvidenceEntry } from "@/evaluations/EvidenceViewer";
import { score } from "@/lib/format";
import type { CriterionScore, Evaluation, Rubric, Submission, Verification } from "@/types/api";

/** Both evaluators in one table, one row per rubric criterion. Large differences are marked and start open. */
export function CriteriaComparison({ rubric, submission, evaluationA, evaluationB, verification }: {
  rubric: Rubric;
  submission: Submission;
  evaluationA: Evaluation | null;
  evaluationB: Evaluation | null;
  verification: Verification | null;
}) {
  const flagged = verification?.criterion_differences.filter((item) => item.flagged) ?? [];
  const [open, setOpen] = useState<string[]>(() => flagged.map((item) => item.criterion_key));
  const [shown, setShown] = useState<number | null>(null);
  const allOpen = open.length === rubric.criteria.length;

  const find = (evaluation: Evaluation | null, key: string) => evaluation?.criterion_scores.find((item) => item.criterion_key === key);
  const entries = useMemo(
    () => rubric.criteria.flatMap(({ criterion_key, name }) =>
      ([["A", evaluationA], ["B", evaluationB]] as const).flatMap(([slot, evaluation]) =>
        (find(evaluation, criterion_key)?.evidence ?? []).map((evidence): EvidenceEntry => ({ slot, criterion: name, evidence })),
      ),
    ),
    [rubric, evaluationA, evaluationB],
  );
  const toggle = (key: string) => setOpen(open.includes(key) ? open.filter((item) => item !== key) : [...open, key]);

  return (
    <section aria-labelledby="criteria-title" className="min-w-0 rounded-xl border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 py-4">
        <div>
          <h2 id="criteria-title" className="text-[0.9375rem] font-semibold">Criterion-wise comparison</h2>
          <p className="mt-0.5 text-[0.8125rem] text-muted">
            {flagged.length
              ? `${flagged.length} ${flagged.length === 1 ? "criterion has" : "criteria have"} a large difference between A and B.`
              : "Open a criterion to read the feedback and the evidence of both evaluators."}
          </p>
        </div>
        <Button look="secondary" size="sm" onClick={() => setOpen(allOpen ? [] : rubric.criteria.map((item) => item.criterion_key))}>
          {allOpen ? "Collapse all" : "Expand all"}
        </Button>
      </div>
      <div className="relative overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-y border-line bg-canvas text-xs text-muted">
            <tr>
              <th scope="col" className="py-2.5 pl-5 pr-3 font-medium">Criterion</th>
              <th scope="col" className="w-16 py-2.5 pr-3 font-medium"><span className="flex items-center gap-1.5"><SlotMark slot="A" className="size-4.5 text-[0.625rem]" /> A</span></th>
              <th scope="col" className="hidden w-[30%] py-2.5 pr-3 font-medium md:table-cell">
                <span className="flex justify-between font-mono text-[0.625rem] uppercase tracking-[0.08em]"><span>← A</span><span>B →</span></span>
              </th>
              <th scope="col" className="w-16 py-2.5 pr-3 font-medium"><span className="flex items-center gap-1.5"><SlotMark slot="B" className="size-4.5 text-[0.625rem]" /> B</span></th>
              <th scope="col" className="w-24 py-2.5 pr-3 font-medium sm:w-48">Difference</th>
              <th scope="col" className="w-12 py-2.5 pr-5"><span className="sr-only">Details</span></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rubric.criteria.map((criterion) => {
              const key = criterion.criterion_key;
              const a = find(evaluationA, key);
              const b = find(evaluationB, key);
              const difference = verification?.criterion_differences.find((item) => item.criterion_key === key);
              const isOpen = open.includes(key);
              return (
                <Fragment key={key}>
                  <tr className={`cursor-pointer transition-colors ${difference?.flagged ? "bg-warning-bg/60 hover:bg-warning-bg" : "hover:bg-canvas"}`}
                    onClick={() => toggle(key)}>
                    <td className="py-3 pl-5 pr-3">
                      <span className="block font-medium">{criterion.name}</span>
                      <span className="text-xs text-muted">Maximum {score(criterion.max_score)}</span>
                    </td>
                    <td className="py-3 pr-3 font-semibold tabular-nums">{a ? score(a.score) : "–"}</td>
                    <td className="hidden py-3 pr-3 md:table-cell"><Butterfly a={a?.score} b={b?.score} max={criterion.max_score} /></td>
                    <td className="py-3 pr-3 font-semibold tabular-nums">{b ? score(b.score) : "–"}</td>
                    <td className="py-3 pr-3">
                      {difference ? (
                        <span className={`inline-flex items-center gap-1.5 whitespace-nowrap tabular-nums ${difference.flagged ? "font-medium text-warning-ink" : "text-soft"}`}>
                          {difference.flagged && <TriangleAlert aria-hidden className="size-3.5 text-warning" />}
                          {score(difference.difference)}
                          {difference.flagged && <span className="hidden font-normal sm:inline">· Large difference</span>}
                        </span>
                      ) : <span className="text-muted">–</span>}
                    </td>
                    <td className="py-3 pr-5 text-right">
                      <button type="button" aria-expanded={isOpen} aria-label={`${isOpen ? "Hide" : "Show"} the details of ${criterion.name}`}
                        onClick={(event) => { event.stopPropagation(); toggle(key); }}
                        className="inline-flex size-7 items-center justify-center rounded-md text-muted transition-colors hover:bg-subtle hover:text-ink">
                        <ChevronDown aria-hidden className={`size-4 transition-transform ${isOpen ? "rotate-180" : ""}`} />
                      </button>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="bg-canvas/60">
                      <td colSpan={6} className="px-5 pb-5 pt-3">
                        <p className="mb-4 text-[0.8125rem] text-muted">{criterion.description}</p>
                        <div className="grid gap-5 md:grid-cols-2">
                          {([["A", a], ["B", b]] as const).map(([slot, result]) => (
                            <Side key={slot} slot={slot} result={result}
                              onOpen={(evidence) => setShown(entries.findIndex((entry) => entry.evidence === evidence))} />
                          ))}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
      <EvidenceViewer entries={entries} index={shown} submission={submission} onChange={setShown} />
    </section>
  );
}

/** A grows to the left, B to the right, both as a share of the maximum. Unequal wings show the disagreement. */
function Butterfly({ a, b, max }: { a: string | undefined; b: string | undefined; max: string }) {
  const share = (value: string | undefined) => (value ? Math.min(100, (Number(value) / Number(max)) * 100) : 0);
  return (
    <span aria-hidden className="flex h-2.5 items-center gap-px">
      <span className="flex h-full flex-1 justify-end overflow-hidden rounded-l-sm bg-subtle">
        <span className="h-full rounded-l-sm bg-eval-a transition-[width] duration-700 ease-out" style={{ width: `${share(a)}%` }} />
      </span>
      <span className="h-4 w-px bg-ink/40" />
      <span className="flex h-full flex-1 overflow-hidden rounded-r-sm bg-subtle">
        <span className="h-full rounded-r-sm bg-eval-b transition-[width] duration-700 ease-out" style={{ width: `${share(b)}%` }} />
      </span>
    </span>
  );
}

function Side({ slot, result, onOpen }: {
  slot: "A" | "B";
  result: CriterionScore | undefined;
  onOpen: (evidence: CriterionScore["evidence"][number]) => void;
}) {
  return (
    <div className="min-w-0 space-y-2.5 text-sm">
      <p className="flex items-center gap-2 font-medium">
        <SlotMark slot={slot} className="size-5 text-[0.6875rem]" />
        Evaluator {slot}: {result ? `${score(result.score)} of ${score(result.max_score)}` : "no usable score"}
      </p>
      {result && <p className="break-words leading-relaxed text-soft">{result.feedback}</p>}
      {result?.evidence.map((evidence, index) => (
        <EvidenceButton key={index} evidence={evidence} onOpen={() => onOpen(evidence)} />
      ))}
      {result && result.evidence.length === 0 && <p className="text-xs text-muted">This evaluator gave no quote.</p>}
    </div>
  );
}
