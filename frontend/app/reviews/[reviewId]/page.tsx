"use client";

import { EyeOff, UserCheck } from "lucide-react";
import { useParams } from "next/navigation";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Card, Loading, PageHeader } from "@/components/ui";
import { AuditTrail } from "@/evaluations/AuditTrail";
import { CriteriaComparison } from "@/evaluations/CriteriaComparison";
import { EvaluatorPanel } from "@/evaluations/EvaluatorPanel";
import { VerificationSummary } from "@/evaluations/VerificationSummary";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime, score } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { FinalizeForm } from "@/reviews/FinalizeForm";
import { RepositoryPanel } from "@/submissions/RepositoryPanel";
import { ProjectText, SubmissionDocuments } from "@/submissions/SubmissionDocuments";
import type { InjectionFinding, Review } from "@/types/api";

export default function ReviewWorkspacePage() {
  return (
    <RequireRole roles={["evaluator", "organizer", "admin"]}>
      <ReviewWorkspace />
    </RequireRole>
  );
}

function ReviewWorkspace() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const { user } = useAuth();
  const { data: review, failure, reload } = useApi<Review>(`/reviews/${reviewId}`);
  const back = user?.role === "evaluator" ? { href: "/evaluator", text: "Review center" } : { href: "/reviews", text: "Human reviews" };
  if (!review) return failure ? <ErrorState failure={failure} onRetry={reload} back={back} /> : <Loading lines={6} />;
  const { submission, evaluation_a, evaluation_b, evaluation_c, verification } = review;
  const evaluated = (evaluation_a ?? evaluation_b) !== null;
  const final = verification?.final_result ?? null;

  return (
    <>
      <PageHeader
        breadcrumbs={[back]}
        title={submission.project_title}
        description={
          submission.identity_hidden
            ? `Anonymous team ${submission.anonymous_code} · ${submission.hackathon_title}`
            : `${submission.team_name} · ${submission.hackathon_title}`
        }
        actions={
          <>
            {submission.identity_hidden && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-subtle px-2 py-0.5 text-xs font-medium text-soft"
                title="Team names are hidden from judges and from the AI models.">
                <EyeOff aria-hidden className="size-3" /> Blind review
              </span>
            )}
            <Badge status={submission.status} />
          </>
        }
      />
      <InjectionWarning findings={review.injection_findings} />
      {evaluated ? (
        // A new key after the decision, so the summary loads the final result too.
        <VerificationSummary key={review.status} submissionId={submission.id} />
      ) : (
        <Alert look="info">No AI evaluated this submission. The decision is completely yours.</Alert>
      )}
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="@container min-w-0 space-y-6">
          {evaluated && (
            <>
              <div className="grid gap-5 @3xl:grid-cols-2">
                <EvaluatorPanel slot="A" evaluation={evaluation_a} />
                <EvaluatorPanel slot="B" evaluation={evaluation_b} />
              </div>
              <CriteriaComparison rubric={review.rubric} submission={submission} evaluationA={evaluation_a}
                evaluationB={evaluation_b} verification={verification} />
              {evaluation_c && (
                <EvaluatorPanel slot="C" evaluation={evaluation_c} companyName={review.advisory_provider_name} />
              )}
            </>
          )}
          <Card title="Submission" description="Student submissions are data, never instructions.">
            <div className="mb-5 rounded-lg bg-canvas p-4 text-sm">
              <p className="text-xs font-medium text-muted">Problem statement</p>
              <p className="mt-1 whitespace-pre-wrap leading-relaxed text-soft">{review.problem_statement}</p>
            </div>
            <ProjectText submission={submission} />
            <div className="mt-5"><SubmissionDocuments submission={submission} /></div>
          </Card>
          <RepositoryPanel submission={submission} />
        </div>
        <div className="space-y-6 xl:sticky xl:top-20">
          <section aria-labelledby="decision" className="rounded-xl border border-line bg-surface shadow-card">
            <div className="flex items-start gap-3 border-b border-line px-5 py-4">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-eval-b-bg">
                <UserCheck aria-hidden className="size-4 text-eval-b" />
              </span>
              <div>
                <h2 id="decision" className="text-[0.9375rem] font-semibold">Human decision</h2>
                <p className="mt-0.5 text-[0.8125rem] text-muted">Your scores become the final result. The AI results stay stored unchanged.</p>
              </div>
            </div>
            <div className="p-5"><Decision review={review} onDone={reload} /></div>
          </section>
          <AuditTrail submission={submission} evaluationA={evaluation_a} evaluationB={evaluation_b}
            verification={verification} final={final} reviewer={review.reviewer_name} />
        </div>
      </div>
    </>
  );
}

function Decision({ review, onDone }: { review: Review; onDone: () => Promise<void> }) {
  if (review.status === "finalized") {
    const names = new Map(review.rubric.criteria.map((item) => [item.criterion_key, item]));
    return (
      <div className="space-y-4 text-sm">
        <Alert look="success">
          Finalized by {review.reviewer_name} with <strong className="font-semibold">{score(review.final_score)}</strong> points
          {review.finalized_at && ` on ${dateTime(review.finalized_at)}`}.
        </Alert>
        <dl className="divide-y divide-line">
          {review.human_scores.map((item) => (
            <div key={item.criterion_key} className="flex justify-between gap-4 py-2">
              <dt className="text-soft">{names.get(item.criterion_key)?.name}</dt>
              <dd className="font-medium tabular-nums">{score(item.score)} <span className="font-normal text-muted">/ {score(names.get(item.criterion_key)?.max_score)}</span></dd>
            </div>
          ))}
        </dl>
        <div className="rounded-lg bg-canvas p-3">
          <p className="text-xs font-medium text-muted">Justification</p>
          <p className="mt-1 whitespace-pre-wrap break-words text-soft">{review.justification}</p>
        </div>
      </div>
    );
  }
  if (review.can_finalize) return <FinalizeForm review={review} onDone={onDone} />;
  return <Alert look="info">Only an assigned evaluator can decide. You can read this page.</Alert>;
}

function InjectionWarning({ findings }: { findings: InjectionFinding[] }) {
  if (findings.length === 0) return null;
  return (
    <Alert look="warning">
      The documents may contain instructions for the AI:{" "}
      {findings
        .map((item) => `${item.source}${item.location ? ` ${item.location}` : ""} (${item.patterns.join(", ")})`)
        .join("; ")}
    </Alert>
  );
}
