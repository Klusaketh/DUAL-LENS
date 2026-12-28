"use client";

import { useParams, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Tabs, type Tab } from "@/components/Tabs";
import { Badge, Card, Loading, PageHeader } from "@/components/ui";
import { AppealsSection } from "@/dashboard/Appeals";
import { AuditTable } from "@/dashboard/AuditTable";
import { EvaluationSection } from "@/dashboard/EvaluationSection";
import { InsightsSection } from "@/dashboard/InsightsSection";
import { JudgesSection, type JudgeList } from "@/dashboard/JudgesSection";
import { RubricSection } from "@/dashboard/RubricSection";
import { TeamsSection } from "@/dashboard/TeamsSection";
import { RequireRole } from "@/lib/auth";
import { deadlines } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { EventMetrics, Hackathon, HackathonReport } from "@/types/api";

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
  const tab = useSearchParams().get("tab") ?? "evaluation";
  const event = useApi<Hackathon>(`/hackathons/${hackathonId}`);
  // Always live until the release: a started project counts as waiting for a moment, before it is evaluated.
  const report = useApi<HackathonReport>(`/reports/hackathons/${hackathonId}`, (data) =>
    data.evaluating + data.awaiting_verification > 0 ? 1500 : event.data?.results_released_at ? false : 3000);
  const judges = useApi<JudgeList>(`/hackathons/${hackathonId}/evaluators`);
  const evaluated = report.data?.submissions.filter((row) => row.decision !== null || row.final_score !== null).length ?? 0;
  // The number in the path loads the metrics again whenever another project is finished.
  const metrics = useApi<EventMetrics>(evaluated > 0 ? `/reports/hackathons/${hackathonId}/metrics?evaluated=${evaluated}` : null);
  const hackathon = event.data;
  if (!hackathon || !report.data) {
    const failure = event.failure ?? report.failure;
    return failure
      ? <ErrorState failure={failure} onRetry={async () => { await Promise.all([event.reload(), report.reload()]); }} back={{ href: "/organizer/hackathons", text: "All hackathons" }} />
      : <Loading lines={6} />;
  }

  const reload = async () => { await Promise.all([event.reload(), report.reload()]); };
  const appeals = metrics.data?.appeals ?? [];
  const tabs: Tab[] = [
    {
      key: "evaluation", text: "Evaluation",
      content: <EvaluationSection hackathon={hackathon} report={report.data} judges={judges.data?.assigned.length ?? null} onChange={reload} />,
    },
    { key: "insights", text: "Insights", content: <InsightsSection report={report.data} metrics={metrics} /> },
    { key: "rubric", text: "Rubric", content: <RubricSection hackathon={hackathon} onChange={reload} /> },
    { key: "teams", text: "Teams", content: <TeamsSection hackathon={hackathon} /> },
    { key: "judges", text: "Judges", count: judges.data?.assigned.length, content: <JudgesSection hackathon={hackathon} judges={judges} onChange={judges.reload} /> },
    ...(hackathon.results_released_at ? [{ key: "appeals", text: "Appeals", count: appeals.length, content: <AppealsSection appeals={appeals} onAnswered={metrics.reload} /> }] : []),
    {
      key: "problem", text: "Problem",
      content: (
        <Card title="Problem statement" description="Teams, judges and both AI evaluators read this text.">
          <p className="max-w-3xl whitespace-pre-wrap text-sm leading-relaxed text-soft">{hackathon.problem_statement}</p>
        </Card>
      ),
    },
    { key: "audit", text: "Audit log", content: <AuditTable hackathonId={hackathon.id} /> },
  ];

  return (
    <>
      <PageHeader breadcrumbs={[{ href: "/organizer/hackathons", text: "Hackathons" }]} title={hackathon.title}
        description={deadlines(hackathon)} actions={<Badge status={hackathon.status} />} />
      {/* A link such as "?tab=judges" opens that tab, also from inside this page. */}
      <Tabs key={tab} label="Sections of this hackathon" start={tab} tabs={tabs} />
    </>
  );
}
