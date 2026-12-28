"use client";

import { ArrowRight, Download, Inbox, Link2, Play, Send, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { ConfirmDialog } from "@/components/Dialog";
import { Alert, Badge, Button, ButtonLink, Card, Empty, linkStyle, Table } from "@/components/ui";
import { EventStages } from "@/dashboard/EventStages";
import { DifferenceCell } from "@/dashboard/ScoreCells";
import { count, eventProgress, unreadLinks } from "@/dashboard/stages";
import { api, LONG_TIMEOUT_MS } from "@/lib/api";
import { reasonText, score } from "@/lib/format";
import { messageOf, useAction } from "@/lib/hooks";
import type { Hackathon, HackathonReport } from "@/types/api";

type Question = "start" | "release" | "close" | null;

/** Leads the organizer from the closed hackathon to the released results. */
export function EvaluationSection({ hackathon, report, judges, onChange }: {
  hackathon: Hackathon;
  report: HackathonReport;
  /** The number of assigned judges, or null while it is loading. */
  judges: number | null;
  onChange: () => Promise<void>;
}) {
  const { busy, error, run } = useAction();
  const [question, setQuestion] = useState<Question>(null);
  const [reading, setReading] = useState<{ done: number; all: number } | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const requestKey = useRef<string | null>(null);
  const progress = eventProgress(hackathon, report, judges);
  const unread = unreadLinks(report);

  const perform = (action: () => Promise<unknown>) =>
    run(async () => {
      await action();
      await onChange();
    });

  const setStatus = (status: "open" | "closed") => perform(() => api.patch(`/hackathons/${hackathon.id}`, { status }));

  /** The same key is used again when the request is repeated after an error. */
  const start = () =>
    perform(async () => {
      requestKey.current ??= crypto.randomUUID();
      await api.post(`/hackathons/${hackathon.id}/evaluate`, undefined, requestKey.current, LONG_TIMEOUT_MS);
      requestKey.current = null;
    });

  /** One project after the other. A repository that cannot be read does not stop the rest. */
  const readLinks = () =>
    perform(async () => {
      const failed: string[] = [];
      setProblems([]);
      try {
        for (const [index, row] of unread.entries()) {
          setReading({ done: index, all: unread.length });
          try {
            await api.post(`/submissions/${row.submission_id}/snapshot`);
          } catch (problem) {
            failed.push(`${row.project_title}: ${messageOf(problem)}`);
          }
        }
      } finally {
        setReading(null);
        setProblems(failed);
      }
    });

  const actions = {
    approve_rubric: <ButtonLink look="primary" href="?tab=rubric">Open the rubric</ButtonLink>,
    open: <Button busy={busy} onClick={() => void setStatus("open")}>Open for submissions</Button>,
    close: <Button look="secondary" onClick={() => setQuestion("close")}>Close submissions now</Button>,
    read_links: (
      <>
        <Button look="ghost" disabled={busy} onClick={() => setQuestion("start")}>Skip this step</Button>
        <Button busy={busy} onClick={readLinks}>
          {!busy && <Link2 aria-hidden className="size-4" />}
          {reading ? `Reading ${reading.done + 1} of ${reading.all}` : `Read ${count(unread.length, "link")}`}
        </Button>
      </>
    ),
    start: <Button busy={busy} onClick={start}>{!busy && <Play aria-hidden className="size-4" />} {report.awaiting_evaluations ? "Start evaluation" : "Close drafts"}</Button>,
    assign_judge: <ButtonLink look="primary" href="?tab=judges">Add a judge</ButtonLink>,
    release: <Button onClick={() => setQuestion("release")}><Send aria-hidden className="size-4" /> Release results</Button>,
    ranking: <ButtonLink href="?tab=insights">Open the ranking</ButtonLink>,
  };
  const questions = {
    start: {
      title: `Start without ${count(unread.length, "link")}?`, action: "Start evaluation", confirm: start,
      text: "The evaluators then see only the uploaded documents of these projects. Every project with an unread GitHub link goes to a judge, even if both scores agree.",
    },
    close: {
      title: "Close submissions now?", action: "Close submissions", confirm: () => setStatus("closed"),
      text: "Teams can no longer change or hand in their projects. A closed hackathon cannot be opened again.",
    },
    release: {
      title: "Release the results?", action: "Release results", confirm: () => perform(() => api.post(`/hackathons/${hackathon.id}/release-results`)),
      text: `All teams of "${hackathon.title}" will see their final scores. This cannot be undone.`,
    },
  };
  const asked = question && questions[question];

  return (
    <>
      <EventStages progress={progress}>{progress.action && actions[progress.action]}</EventStages>
      {question === null && <Alert>{error}</Alert>}
      {problems.length > 0 && (
        <Alert look="warning">
          <p className="font-medium">{count(problems.length, "link")} could not be read. Try again, or start and let a judge look at {problems.length === 1 ? "it" : "them"}.</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4">{problems.map((text) => <li key={text}>{text}</li>)}</ul>
        </Alert>
      )}
      <Card
        flush
        title={count(report.total_submissions, "project")}
        description="Two circles close together mean that both evaluators gave a similar total. An amber dot means that a judge decides."
        actions={report.total_submissions > 0 && (
          <Button look="secondary" disabled={busy}
            onClick={() => run(() => api.download(`/reports/hackathons/${hackathon.id}/export.csv`, `${hackathon.title}.csv`))}>
            <Download aria-hidden className="size-4" /> CSV
          </Button>
        )}
      >
        {report.submissions.length === 0 ? (
          <Empty icon={Inbox} title="No projects yet">Teams can create a project while the hackathon is open.</Empty>
        ) : (
          <Table head={["Project", "Status", "A", "B", "Difference", "Final", "Why a judge decides", ""]}>
            {report.submissions.map((row) => (
              <tr key={row.submission_id}>
                <td className="min-w-48">
                  <Link className={linkStyle} href={`/submissions/${row.submission_id}`}>{row.project_title}</Link>
                  <p className="text-xs text-muted">{row.team_name}</p>
                </td>
                <td>
                  <Badge status={row.status} />
                  {row.status === "awaiting_evaluations" && row.has_links && (
                    <p className={`mt-1 text-xs ${row.links_captured ? "text-muted" : "text-warning-ink"}`}>{row.links_captured ? "Links read" : "Links not read"}</p>
                  )}
                </td>
                <td className="tabular-nums">{score(row.total_a)}</td>
                <td className="tabular-nums">{score(row.total_b)}</td>
                <td>{row.decision ? <DifferenceCell row={row} status={row.status} /> : <span className="text-muted">–</span>}</td>
                <td className="text-base font-semibold tabular-nums">{score(row.final_score)}</td>
                <td className="min-w-52 text-soft">{row.reasons.map(reasonText).join(". ")}</td>
                <td className="whitespace-nowrap text-right">
                  {hackathon.status === "evaluating" && row.status === "failed" ? (
                    <Button look="secondary" size="sm" disabled={busy}
                      onClick={() => perform(() => api.post(`/submissions/${row.submission_id}/send-to-review`))}>
                      <UserCheck aria-hidden className="size-3.5" /> Send to a judge
                    </Button>
                  ) : row.status !== "draft" && (
                    <ButtonLink size="sm" href={`/submissions/${row.submission_id}`}>Compare <ArrowRight aria-hidden className="size-3.5" /></ButtonLink>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      {asked && (
        <ConfirmDialog open confirmWord={question === "release" ? "RELEASE" : question === "close" ? "CLOSE" : undefined}
          title={asked.title} action={asked.action} busy={busy} error={error} onClose={() => setQuestion(null)}
          onConfirm={async () => { if (await asked.confirm()) setQuestion(null); }}>
          <p>{asked.text}</p>
        </ConfirmDialog>
      )}
    </>
  );
}
