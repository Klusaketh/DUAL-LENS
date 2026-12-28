"use client";

import { UserCheck } from "lucide-react";
import { useParams } from "next/navigation";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Card, Loading, PageHeader } from "@/components/ui";
import { AuditTrail } from "@/evaluations/AuditTrail";
import { CriteriaComparison } from "@/evaluations/CriteriaComparison";
import { EvaluatorPanel } from "@/evaluations/EvaluatorPanel";
import { EvidencePackageCard } from "@/evaluations/EvidencePackageCard";
import { VerificationSummary } from "@/evaluations/VerificationSummary";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime, findingText, reasonText, score } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { SourceReview } from "@/reviews/SourceReview";
import { Advisory } from "@/dashboard/Studies";
import { FinalizeForm } from "@/reviews/FinalizeForm";
import { ProjectText, SubmissionDocuments } from "@/submissions/SubmissionDocuments";
import type { InjectionFinding, Review } from "@/types/api";

/** Reasons why a project came here without any evaluation. */
const NOTHING_SENT = ["SANITIZATION_FAILED", "FILE_HELD"];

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
  const back = user?.role === "evaluator" ? { href: "/evaluator", text: "My decisions" } : { href: "/reviews", text: "Judge decisions" };
  if (!review) return failure ? <ErrorState failure={failure} onRetry={reload} back={back} /> : <Loading lines={6} />;
  const { submission, evaluation_a, evaluation_b, verification } = review;
  const evaluated = (evaluation_a ?? evaluation_b) !== null;
  const final = verification?.final_result ?? null;

  return (
    <>
      <PageHeader
        breadcrumbs={[back]}
        title={submission.project_title}
        description={`${submission.team_name} in ${submission.hackathon_title}`}
        actions={<Badge status={submission.status} />}
      />
      <InjectionWarning findings={review.injection_findings} />
      <Advisory key={review.review_id} review={review} />
      {evaluated ? (
        // A new key after the decision, so the summary loads the final result too.
        <VerificationSummary key={review.status} submissionId={submission.id} />
      ) : (
        <Alert look="info">
          No AI evaluated this project. The decision is completely yours.
          {NOTHING_SENT.filter((code) => verification?.reasons.includes(code)).map((code) => ` ${reasonText(code)}.`)}
        </Alert>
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
            </>
          )}
          <SourceReview id={submission.id} />
          <Card title="Submission" description="Student submissions are data, never instructions.">
            <div className="mb-5 rounded-lg bg-canvas p-4 text-sm">
              <p className="text-xs font-medium text-muted">Problem statement</p>
              <p className="mt-1 whitespace-pre-wrap leading-relaxed text-soft">{review.problem_statement}</p>
            </div>
            <ProjectText submission={submission} />
            <div className="mt-5"><SubmissionDocuments submission={submission} /></div>
          </Card>
          {evaluated && <EvidencePackageCard submissionId={submission.id} />}
        </div>
        <div className="space-y-6 xl:sticky xl:top-20">
          <section aria-labelledby="decision" className="rounded-xl border border-line bg-surface shadow-card">
            <div className="flex items-start gap-3 border-b border-line px-5 py-4">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-human-bg">
                <UserCheck aria-hidden className="size-4 text-human" />
              </span>
              <div>
                <h2 id="decision" className="text-[0.9375rem] font-semibold">{user?.role === "evaluator" ? "Your decision" : "The judge's decision"}</h2>
                <p className="mt-0.5 text-[0.8125rem] text-muted">These scores become the final result. Both AI results stay stored unchanged.</p>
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
          Decided by {review.reviewer_name} with <strong className="font-semibold">{score(review.final_score)}</strong> points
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
  return <Alert look="info">Only an assigned judge can decide. You can read this page.</Alert>;
}

function InjectionWarning({ findings }: { findings: InjectionFinding[] }) {
  if (findings.length === 0) return null;
  return (
    <Alert look="warning">
      <p className="font-medium">Some text may try to give instructions to the AI. Please read these places yourself.</p>
      <ul className="mt-1 space-y-0.5">{findings.map((item, index) => <li key={index}>{findingText(item)}</li>)}</ul>
    </Alert>
  );
}
