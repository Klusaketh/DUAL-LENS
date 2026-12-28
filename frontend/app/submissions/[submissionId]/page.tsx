"use client";

import { Play } from "lucide-react";
import { useParams } from "next/navigation";
import { useRef } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Loading, PageHeader, type Crumb } from "@/components/ui";
import { SourceReview } from "@/reviews/SourceReview";
import { Consistency } from "@/dashboard/Studies";
import { AuditTrail } from "@/evaluations/AuditTrail";
import { CriteriaComparison } from "@/evaluations/CriteriaComparison";
import { EvaluatorPanel } from "@/evaluations/EvaluatorPanel";
import { EvidencePackageCard } from "@/evaluations/EvidencePackageCard";
import { FinalResultCard } from "@/evaluations/FinalResultCard";
import { VerificationSummary } from "@/evaluations/VerificationSummary";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { ProjectText, SubmissionDocuments } from "@/submissions/SubmissionDocuments";
import type { SubmissionReport } from "@/types/api";

export default function EvaluationComparisonPage() {
  return (
    <RequireRole roles={["organizer", "evaluator", "admin"]}>
      <Comparison />
    </RequireRole>
  );
}

const RUNNING = ["awaiting_evaluations", "evaluating", "awaiting_verification"];

function Comparison() {
  const { submissionId } = useParams<{ submissionId: string }>();
  const { user } = useAuth();
  const { data: report, error, failure, reload } = useApi<SubmissionReport>(
    `/reports/submissions/${submissionId}`,
    ({ submission }) => RUNNING.includes(submission.status),
  );
  const { busy, error: actionError, run } = useAction();
  const requestKey = useRef<string | null>(null);
  if (!report) {
    return failure
      ? <ErrorState failure={failure} onRetry={reload} back={{ href: "/submissions", text: "All submissions" }} />
      : <Loading lines={6} />;
  }
  const { submission, rubric, evaluation_a, evaluation_b, verification } = report;
  const evaluated = (evaluation_a ?? evaluation_b) !== null;

  /** The same key is used again when the request is repeated after an error. */
  const start = () =>
    run(async () => {
      requestKey.current ??= crypto.randomUUID();
      await api.post(`/submissions/${submissionId}/evaluate`, undefined, requestKey.current);
      requestKey.current = null;
      await reload();
    });

  const breadcrumbs: Crumb[] = user?.role === "organizer"
    ? [{ href: "/organizer/hackathons", text: "Hackathons" }, { href: `/organizer/${submission.hackathon_id}`, text: submission.hackathon_title }]
    : [{ href: "/submissions", text: "Submissions" }];

  return (
    <>
      <PageHeader
        breadcrumbs={breadcrumbs}
        title={submission.project_title}
        description={`${submission.team_name} in ${submission.hackathon_title}${submission.submitted_at ? `, handed in ${dateTime(submission.submitted_at)}` : ""}`}
        actions={
          <>
            <Badge status={submission.status} />
            {user?.role === "organizer" && submission.status === "awaiting_evaluations" && (
              <Button busy={busy} onClick={start}>{!busy && <Play aria-hidden className="size-4" />} Evaluate this project</Button>
            )}
          </>
        }
      />
      <Alert>{actionError ?? error}</Alert>
      {user?.role === "admin" && verification && evaluated && <Consistency key={submissionId} id={submissionId} />}
      {submission.status !== "draft" && <VerificationSummary submissionId={submissionId} waitForStart onSettled={reload} />}
      {evaluated && (
        <div className="grid gap-5 md:grid-cols-2">
          <EvaluatorPanel slot="A" evaluation={evaluation_a} />
          <EvaluatorPanel slot="B" evaluation={evaluation_b} />
        </div>
      )}
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="min-w-0 space-y-6">
          {evaluated && rubric && (
            <CriteriaComparison rubric={rubric} submission={submission} evaluationA={evaluation_a}
              evaluationB={evaluation_b} verification={verification} />
          )}
          <Card title="Submission" description="What the team handed in. Both evaluators read the text of these documents.">
            <ProjectText submission={submission} />
            <div className="mt-5"><SubmissionDocuments submission={submission} /></div>
          </Card>
          {evaluated && <SourceReview id={submissionId} />}
          {evaluated && <EvidencePackageCard submissionId={submissionId} />}
        </div>
        <div className="space-y-6">
          {report.final_result && (
            <FinalResultCard final={report.final_result} criteria={report.final_criteria}
              reviewer={report.reviewer_name} justification={report.justification} />
          )}
          <AuditTrail submission={submission} evaluationA={evaluation_a} evaluationB={evaluation_b}
            verification={verification} final={report.final_result} reviewer={report.reviewer_name} />
        </div>
      </div>
    </>
  );
}
