"use client";

import { ChartColumn, CircleCheckBig, ClipboardCheck, Download, FileText, ScanSearch, Sigma } from "lucide-react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, ButtonLink, Card, Empty, Loading, PageHeader, Stat, Table } from "@/components/ui";
import { allRows, meanScore, summarize } from "@/dashboard/overview";
import { tooFarApart } from "@/dashboard/ScoreCells";
import { ModelSettings } from "@/dashboard/Studies";
import { StatusDistribution } from "@/dashboard/StatusDistribution";
import { useOverview } from "@/dashboard/useOverview";
import { api } from "@/lib/api";
import { RequireRole, useAuth } from "@/lib/auth";
import { score } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { ReportRow } from "@/types/api";

export default function ReportsPage() {
  return (
    <RequireRole roles={["organizer", "admin"]}>
      <Reports />
    </RequireRole>
  );
}

const SCORE_BANDS = [[0, 50, "< 50"], [50, 60, "50–59"], [60, 70, "60–69"], [70, 80, "70–79"], [80, 90, "80–89"], [90, 101, "90–100"]] as const;
const DIFFERENCE_BANDS = [[0, 2.5, "0–2"], [2.5, 5.5, "2.5–5"], [5.5, 10.5, "5.5–10"], [10.5, 101, "> 10"]] as const;

function Reports() {
  const { user } = useAuth();
  const { data, error, failure, reload } = useOverview(user!.role);
  const { busy, error: downloadError, run } = useAction();
  const header = <PageHeader title="Reports" description="Evaluation results across all hackathons. Every number comes from the stored results." />;
  if (!data) return <>{header}{failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={6} />}</>;

  const { hackathons, reports } = data;
  const numbers = summarize(hackathons, reports);
  const rows = allRows(hackathons, reports);
  const finals = rows.flatMap((row) => (row.final_score ? [row.final_score] : []));
  const compared = rows.filter((row) => row.difference !== null);
  const autoShare = finals.length ? Math.round((rows.filter((row) => row.status === "auto_finalized").length / finals.length) * 100) : null;

  return (
    <>
      {header}
      {user?.role === "admin" && hackathons.length > 0 && <ModelSettings events={hackathons} />}
      <Alert>{error ?? downloadError}</Alert>
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 xl:grid-cols-4">
        <Stat label="Submissions" icon={FileText} value={numbers.submissions} note={`${numbers.submitted} handed in`} />
        <Stat label="Auto-finalized" icon={CircleCheckBig} value={autoShare === null ? "–" : `${autoShare}%`}
          note={finals.length ? `of ${finals.length} final results` : "No final results yet"} />
        <Stat label="Waiting for a judge" icon={ClipboardCheck} value={numbers.pendingReviews} note="Across all hackathons" />
        <Stat label="Average final score" icon={Sigma} value={numbers.averageScore ? score(numbers.averageScore) : "–"}
          note={finals.length ? `From ${finals.length} final results` : "No final results yet"} />
      </dl>

      <div className="grid items-start gap-6 lg:grid-cols-2 xl:grid-cols-3">
        <Card title="Final scores" description="How many projects are in each band, out of 100 marks.">
          {finals.length === 0 ? <Empty icon={ChartColumn}>Final scores appear after the first finalized result.</Empty> : (
            <Columns bands={SCORE_BANDS.map(([from, to, name]) => ({ name, count: finals.filter((value) => Number(value) >= from && Number(value) < to).length }))} />
          )}
        </Card>
        <Card title="Distance between the evaluators" description="How many marks apart the totals of A and B were.">
          {compared.length === 0 ? <Empty icon={ChartColumn}>Nothing has been compared yet.</Empty> : <Agreement rows={compared} />}
        </Card>
        <Card title="Where the projects stand">
          {numbers.submissions > 0 ? <StatusDistribution reports={reports} /> : <Empty icon={FileText}>No submissions yet.</Empty>}
        </Card>
      </div>

      <Card flush title="Hackathons" description="Look for similar projects, or download every result as a CSV file.">
        <Table head={["Hackathon", "Status", "Submissions", "Final results", "Judge decisions", "Average", ""]}>
          {hackathons.map((hackathon) => {
            const report = reports.find((item) => item.hackathon_id === hackathon.id);
            const own = report?.submissions ?? [];
            const ownFinals = own.flatMap((row) => (row.final_score ? [row.final_score] : []));
            const average = meanScore(ownFinals);
            return (
              <tr key={hackathon.id}>
                <td className="min-w-44 font-medium">{hackathon.title}</td>
                <td><Badge status={hackathon.status} /></td>
                <td className="tabular-nums text-soft">{report?.total_submissions ?? 0}</td>
                <td className="tabular-nums text-soft">{ownFinals.length}</td>
                <td className="whitespace-nowrap tabular-nums text-soft">
                  {report ? `${report.manual_review_required} open, ${report.manually_finalized} decided` : "–"}
                </td>
                <td className="font-semibold tabular-nums">{average ? score(average) : "–"}</td>
                <td className="whitespace-nowrap text-right">
                  {(report?.total_submissions ?? 0) > 1 && (
                    <ButtonLink look="ghost" size="sm" href={`/reports/similarity/${hackathon.id}`} aria-label={`Similar projects of ${hackathon.title}`}>
                      <ScanSearch aria-hidden className="size-4" /> Similar
                    </ButtonLink>
                  )}
                  {(report?.total_submissions ?? 0) > 0 && (
                    <Button look="ghost" size="sm" disabled={busy} aria-label={`Download the CSV file of ${hackathon.title}`}
                      onClick={() => run(() => api.download(`/reports/hackathons/${hackathon.id}/export.csv`, `${hackathon.title}.csv`))}>
                      <Download aria-hidden className="size-4" /> CSV
                    </Button>
                  )}
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>
    </>
  );
}

/** Simple vertical bars with the number on top and the band below. */
function Columns({ bands }: { bands: { name: string; count: number }[] }) {
  const highest = Math.max(...bands.map((band) => band.count), 1);
  return (
    <ul className="flex h-48 items-end gap-3">
      {bands.map((band) => (
        <li key={band.name} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
          <span className="text-sm font-semibold tabular-nums">{band.count}</span>
          <span aria-hidden className={`w-full max-w-12 rounded-t ${band.count ? "bg-ink/80" : "bg-subtle"}`}
            style={{ height: `${Math.max(2, (band.count / highest) * 100)}%` }} />
          <span className="whitespace-nowrap text-xs text-muted">{band.name}</span>
        </li>
      ))}
    </ul>
  );
}

function Agreement({ rows }: { rows: ReportRow[] }) {
  const within = rows.filter((row) => !tooFarApart(row)).length;
  const average = meanScore(rows.map((row) => row.difference!));
  const bands = DIFFERENCE_BANDS.map(([from, to, name]) => ({
    name, count: rows.filter((row) => Number(row.difference) >= from && Number(row.difference) < to).length,
  }));
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-[1.75rem] font-semibold leading-none tracking-tight tabular-nums">{Math.round((within / rows.length) * 100)}%</p>
          <p className="mt-1.5 text-xs text-muted">{within} of {rows.length} within 5 marks</p>
        </div>
        <div>
          <p className="text-[1.75rem] font-semibold leading-none tracking-tight tabular-nums">{average ? score(average) : "–"}</p>
          <p className="mt-1.5 text-xs text-muted">Average difference in marks</p>
        </div>
      </div>
      <dl className="space-y-2.5 text-sm">
        {bands.map((band, index) => (
          <div key={band.name} className="grid grid-cols-[4.5rem_1fr_2rem] items-center gap-3">
            <dt className="text-soft">{band.name}</dt>
            <dd aria-hidden className="h-2 overflow-hidden rounded-full bg-subtle">
              <span className={`block h-full rounded-full ${index < 2 ? "bg-success" : "bg-warning"}`}
                style={{ width: `${(band.count / rows.length) * 100}%` }} />
            </dd>
            <dd className="text-right font-medium tabular-nums">{band.count}</dd>
          </div>
        ))}
      </dl>
      <p className="text-xs text-muted">Up to 5 marks apart, the rule can finalize a project by itself (green).</p>
    </div>
  );
}
