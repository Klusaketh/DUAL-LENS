"use client";

import { ArrowRight, Download, Inbox, LoaderCircle, Play, Send, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { ConfirmDialog } from "@/components/Dialog";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, ButtonLink, Card, Empty, linkStyle, Loading, Table } from "@/components/ui";
import { EventInsights } from "./EventInsights";
import { DifferenceCell } from "@/dashboard/ScoreCells";
import { StatusDistribution } from "@/dashboard/StatusDistribution";
import { api } from "@/lib/api";
import { reasonText, score } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon, HackathonReport } from "@/types/api";

/** Start the evaluation, follow it, see all results, release them. */
export function EvaluationSection({ hackathon, onChange }: { hackathon: Hackathon; onChange: () => Promise<void> }) {
  const path = `/reports/hackathons/${hackathon.id}`;
  const active = hackathon.status === "evaluating";
  const { data: report, error, failure, reload } = useApi<HackathonReport>(path, (data) =>
    data.evaluating + data.awaiting_verification > 0 ? 1500 : active || hackathon.submissions_open);
  const { busy, error: actionError, run } = useAction();
  const [snapshot, setSnapshot] = useState("");
  const [releasing, setReleasing] = useState(false);
  const requestKey = useRef<string | null>(null);

  const perform = (action: () => Promise<unknown>) =>
    run(async () => {
      await action();
      await Promise.all([reload(), onChange()]);
    });
  /** The same key is used again when the request is repeated after an error. */
  const start = () =>
    perform(async () => {
      requestKey.current ??= crypto.randomUUID();
      await api.post(`/hackathons/${hackathon.id}/evaluate`, undefined, requestKey.current);
      requestKey.current = null;
    });

  if (!report) return failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={5} />;

  const waiting = report.draft + report.awaiting_evaluations;
  const running = report.evaluating + report.awaiting_verification;
  const unfinished = waiting + running + report.manual_review_required;
  const canStart = !hackathon.submissions_open && ["open", "closed", "evaluating"].includes(hackathon.status) && waiting > 0;

  return (
    <>
      <EventInsights report={report} key={running+"-"+unfinished} />
      <Alert>{releasing ? null : actionError ?? error}</Alert>
      {snapshot && <Alert look="info">{snapshot}</Alert>}
      {hackathon.results_released_at && <Alert look="success">The results are released. Students can see them.</Alert>}
      {running > 0 && (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-brand/15 bg-accent px-3.5 py-2.5 text-sm text-brand-ink">
          <LoaderCircle aria-hidden className="size-4 animate-spin" />
          Evaluating {running} {running === 1 ? "project" : "projects"}. This page updates by itself.
        </p>
      )}
      {report.manual_review_required > 0 && (
        <Alert look="warning">
          {report.manual_review_required} {report.manual_review_required === 1 ? "project waits" : "projects wait"} for a human evaluator.
          Results can be released after that.
        </Alert>
      )}
      <Card
        flush
        title="Results"
        description={hackathon.submissions_open ? "Evaluation can start after the submission deadline." : "Both AI totals, the difference and the final score of every project."}
        actions={
          <>
            {report.total_submissions > 0 && (
              <Button look="secondary" disabled={busy}
                onClick={() => run(() => api.download(`${path}/export.csv`, `${hackathon.title}.csv`))}>
                <Download aria-hidden className="size-4" /> CSV
              </Button>
            )}
            {active && (
              <Button look={unfinished ? "secondary" : "primary"} disabled={busy || unfinished > 0} onClick={() => setReleasing(true)}>
                <Send aria-hidden className="size-4" /> Release results
              </Button>
            )}
            {canStart && (
              <Button busy={busy} disabled={running > 0} onClick={start}>
                {!busy && <Play aria-hidden className="size-4" />} Start evaluation
              </Button>
            )}
          </>
        }
      >
        {report.submissions.length === 0 ? (
          <Empty icon={Inbox} title="No submissions yet">Teams can submit while the hackathon is open.</Empty>
        ) : (
          <>
            <div className="max-w-xl px-5 pb-5"><StatusDistribution reports={[report]} /></div>
            <Table head={["Project", "Status", "A", "B", "Difference", "Final", "Reason for human review", ""]}>
              {report.submissions.map((row) => (
                <tr key={row.submission_id}>
                  <td className="min-w-48">
                    <Link className={linkStyle} href={`/submissions/${row.submission_id}`}>{row.project_title}</Link>
                  {canStart && row.status === "awaiting_evaluations" && (
                    <Button look="secondary" size="sm" disabled={busy} onClick={() => run(async () => {
                      setSnapshot("");
                      const info = await api.post<{revision:string|null;files:number;demo:boolean|null}>(
                        "/submissions/" + row.submission_id + "/snapshot");
                      const demo = info.demo === null ? "No demo" : info.demo ? "Demo reachable" : "Demo reachability unconfirmed";
                      setSnapshot([row.project_title, info.revision?.slice(0, 10), info.files + " source files", demo].filter(Boolean).join(" · "));
                    })}>Capture links</Button>
                  )}
                    <p className="text-xs text-muted">{row.team_name}</p>
                  </td>
                  <td><Badge status={row.status} /></td>
                  <td className="tabular-nums">{score(row.total_a)}</td>
                  <td className="tabular-nums">{score(row.total_b)}</td>
                  <td><DifferenceCell row={row} /></td>
                  <td className="font-semibold tabular-nums">{score(row.final_score)}</td>
                  <td className="min-w-52 text-soft">{row.reasons.map(reasonText).join(". ")}</td>
                  <td className="whitespace-nowrap text-right">
                    {active && row.status === "failed" ? (
                      <Button look="secondary" size="sm" disabled={busy}
                        onClick={() => perform(() => api.post(`/submissions/${row.submission_id}/send-to-review`))}>
                        <UserCheck aria-hidden className="size-3.5" /> Send to a human
                      </Button>
                    ) : row.status !== "draft" && (
                      <ButtonLink size="sm" href={`/submissions/${row.submission_id}`}>Compare <ArrowRight aria-hidden className="size-3.5" /></ButtonLink>
                    )}
                  </td>
                </tr>
              ))}
            </Table>
          </>
        )}
      </Card>
      <ConfirmDialog
        open={releasing} title="Release the results?" action="Release now" busy={busy} error={actionError}
        onClose={() => setReleasing(false)}
        onConfirm={async () => {
          const done = await perform(() => api.post(`/hackathons/${hackathon.id}/release-results`));
          if (done) setReleasing(false);
        }}
      >
        <p>All teams of &quot;{hackathon.title}&quot; will see their final scores. This cannot be undone.</p>
      </ConfirmDialog>
    </>
  );
}
