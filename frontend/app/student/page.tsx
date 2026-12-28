"use client";

import { CalendarClock, Trophy, CheckCircle2, Circle } from "lucide-react";
import Link from "next/link";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Card, Empty, Loading, PageHeader } from "@/components/ui";
import { InvitationNotice } from "@/dashboard/Workspaces";
import { RequireRole } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Hackathon, Page, Submission } from "@/types/api";

export default function StudentPage() {
  return (
    <RequireRole roles={["student"]}>
      <HackathonList />
    </RequireRole>
  );
}

function HackathonList() {
  const hackathons = useApi<Page<Hackathon>>("/hackathons?limit=100");
  const submissions = useApi<Page<Submission>>("/submissions?limit=100");
  const mine = (id: string) => submissions.data?.items.find((item) => item.hackathon_id === id);

  return (
    <>
      <PageHeader title="My hackathons" description="Choose a hackathon to form a team, hand in your project and see your result." />
      <InvitationNotice />
      {!hackathons.data && (hackathons.failure ? <ErrorState failure={hackathons.failure} onRetry={hackathons.reload} /> : <Loading />)}
      {hackathons.data && <Alert look="warning">{submissions.error && `Your projects could not be loaded: ${submissions.error}`}</Alert>}
      {hackathons.data?.items.length === 0 && <Card><Empty icon={Trophy} title="No hackathon yet">Open hackathons appear here.</Empty></Card>}
      <ul className="grid gap-5 md:grid-cols-2">
        {hackathons.data?.items.map((hackathon) => {
          const submission = mine(hackathon.id);
          return (
            <li key={hackathon.id}>
              <Link
                href={`/student/${hackathon.id}`}
                className="group flex h-full flex-col rounded-xl border border-line bg-surface p-5 shadow-card transition-colors duration-150 hover:border-muted"
              >
                <span className="flex items-start justify-between gap-4">
                  <span className="text-base font-semibold leading-snug">{hackathon.title}</span>
                  <Badge status={hackathon.status} />
                </span>
                <span className="mt-2 line-clamp-3 text-sm leading-relaxed text-soft">{hackathon.problem_statement}</span>
                <span className="mt-4 flex items-center gap-2 text-[0.8125rem] text-muted">
                  <CalendarClock aria-hidden className="size-4" /> Deadline {dateTime(hackathon.submission_deadline)}
                </span>
                {submissions.data && (submission || !submissions.data.next_cursor) &&
                  <span className="mt-4 grid grid-cols-3 gap-2 border-t border-line pt-4 text-xs">
                    {["Create project", "Submit", "Results"].map((label,i) => {
                      const done = Boolean([submission, submission?.submitted_at, submission?.results_released][i]);
                      const Icon = done ? CheckCircle2 : Circle;
                      return <span key={label} className={done ? "text-success-ink" : "text-muted"}>
                        <Icon aria-hidden className="mb-1 size-4" />
                        <span className="sr-only">{done ? "Complete" : "Pending"} </span>{label}
                      </span>;
                    })}
                  </span>}
                {submission && (
                  <span className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-canvas px-3.5 py-2.5 text-sm">
                    <span className="font-medium">{submission.project_title}</span>
                    <Badge status={submission.results_released ? "released" : submission.status}
                      text={submission.results_released ? "Result released" : undefined} />
                  </span>
                )}
                <span className="mt-auto pt-5 text-sm font-medium text-brand underline-offset-4 group-hover:underline">
                  {submission?.results_released ? "See your result" : submission ? "Open your project" : "Open hackathon"}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </>
  );
}
