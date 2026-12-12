"use client";

import { DoorClosed, DoorOpen } from "lucide-react";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Tabs } from "@/components/Tabs";
import { Alert, Badge, Button, Card, Loading, PageHeader } from "@/components/ui";
import { AuditTable } from "@/dashboard/AuditTable";
import { EvaluationSection } from "@/dashboard/EvaluationSection";
import { EvaluatorSection } from "@/dashboard/EvaluatorSection";
import { BlindTermsCard } from "@/dashboard/BlindTermsCard";
import { RubricSection } from "@/dashboard/RubricSection";
import { SimilaritySection } from "@/dashboard/SimilaritySection";
import { api } from "@/lib/api";
import { RequireRole } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon } from "@/types/api";

export default function OrganizerHackathonPage() {
  return (
    <RequireRole roles={["organizer"]}>
      <Suspense fallback={<Loading lines={6} />}>
        <ManageHackathon />
      </Suspense>
    </RequireRole>
  );
}

function ManageHackathon() {
  const { hackathonId } = useParams<{ hackathonId: string }>();
  const tab = useSearchParams().get("tab");
  const { data: hackathon, failure, reload } = useApi<Hackathon>(`/hackathons/${hackathonId}`);
  const { busy, error: actionError, run } = useAction();
  if (!hackathon) {
    return failure
      ? <ErrorState failure={failure} onRetry={reload} back={{ href: "/organizer/hackathons", text: "All hackathons" }} />
      : <Loading lines={6} />;
  }

  const setStatus = (status: "open" | "closed") =>
    run(async () => {
      await api.patch(`/hackathons/${hackathonId}`, { status });
      await reload();
    });

  return (
    <>
      <PageHeader
        breadcrumbs={[{ href: "/organizer/hackathons", text: "Hackathons" }]}
        title={hackathon.title}
        description={`Submission deadline: ${dateTime(hackathon.submission_deadline)}`}
        actions={
          <>
            <Badge status={hackathon.status} />
            {hackathon.status === "draft" && (
              <Button busy={busy} onClick={() => setStatus("open")}><DoorOpen aria-hidden className="size-4" /> Open for submissions</Button>
            )}
            {hackathon.status === "open" && (
              <Button look="secondary" busy={busy} onClick={() => setStatus("closed")}>
                <DoorClosed aria-hidden className="size-4" /> Close submissions
              </Button>
            )}
          </>
        }
      />
      <Alert>{actionError}</Alert>
      <Tabs
        label="Sections of this hackathon"
        start={tab ?? (hackathon.active_rubric ? "evaluation" : "rubric")}
        tabs={[
          { key: "evaluation", text: "Evaluation", content: <EvaluationSection hackathon={hackathon} onChange={reload} /> },
          { key: "rubric", text: "Rubric", content: <RubricSection hackathon={hackathon} onChange={reload} /> },
          {
            key: "setup",
            text: "Problem and evaluators",
            content: (
              <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
                <Card title="Problem statement" description="Both AI evaluators read this text.">
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-soft">{hackathon.problem_statement}</p>
                </Card>
                <div className="space-y-6">
                  <EvaluatorSection hackathonId={hackathon.id} />
                  <BlindTermsCard hackathon={hackathon} onChange={reload} />
                </div>
              </div>
            ),
          },
          { key: "similarity", text: "Similarity", content: <SimilaritySection hackathonId={hackathon.id} /> },
          { key: "audit", text: "Audit log", content: <AuditTable hackathonId={hackathon.id} /> },
        ]}
      />
    </>
  );
}
