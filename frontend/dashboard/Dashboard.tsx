"use client";

import { ArrowRight, CircleCheckBig, ClipboardCheck, FileText, Gauge, Inbox, ScrollText, Plus, Sigma } from "lucide-react";
import Link from "next/link";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, ButtonLink, Card, Empty, linkStyle, PageHeader, Skeleton, Stat, Table } from "@/components/ui";
import { allRows, nextSteps, summarize } from "@/dashboard/overview";
import { StatusDistribution } from "@/dashboard/StatusDistribution";
import { useOverview } from "@/dashboard/useOverview";
import { useAuth } from "@/lib/auth";
import { dateTime, label, reasonText, score, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { AuditEntry, Page, Submission } from "@/types/api";

const TWO_COLUMNS = "grid items-start gap-6 xl:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]";

/** The start page of organizers (their own hackathons) and admins (all hackathons). */
export function Dashboard({ role }: { role: "organizer" | "admin" }) {
  const { user } = useAuth();
  const { data, error, failure, reload } = useOverview(role, true);
  const firstName = user?.full_name.split(" ")[0] ?? "";
  const header = (
    <PageHeader
      title={`Welcome back, ${firstName}`}
      description={role === "organizer"
        ? "How the evaluation of your hackathons is going, and what needs your attention."
        : "All hackathons on the platform. Admins can read everything, but cannot change scores."}
      actions={role === "organizer" ? (
        <ButtonLink look="primary" href="/organizer/hackathons?new=1"><Plus aria-hidden className="size-4" /> New hackathon</ButtonLink>
      ) : (
        <ButtonLink href="/admin/audit"><ScrollText aria-hidden className="size-4" /> Audit log</ButtonLink>
      )}
    />
  );
  if (!data) return <>{header}{failure ? <ErrorState failure={failure} onRetry={reload} /> : <Placeholder />}</>;

  const { hackathons, reports, activity } = data;
  const numbers = summarize(hackathons, reports);
  const rows = allRows(hackathons, reports);
  const pending = rows.filter((row) => row.status === "manual_review_required");
  const steps = role === "organizer" ? nextSteps(hackathons, reports) : [];

  return (
    <>
      {header}
      <Alert>{error}</Alert>
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 xl:grid-cols-4">
        <Stat label="Total submissions" icon={FileText} value={numbers.submissions} note={`${numbers.submitted} handed in`} />
        <Stat label="Evaluations completed" icon={CircleCheckBig} value={numbers.evaluated}
          note={numbers.running ? `${numbers.running} running now` : `of ${numbers.submitted} handed in`} />
        <Stat label="Pending human reviews" icon={ClipboardCheck} value={numbers.pendingReviews} note="Waiting for an evaluator" />
        <Stat label="Average final score" icon={Sigma} value={numbers.averageScore ? score(numbers.averageScore) : "–"}
          note={numbers.finalScores ? `From ${numbers.finalScores} final results` : "No final results yet"} />
      </dl>

      {steps.length > 0 && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-brand/15 bg-accent px-5 py-3.5">
          <Gauge aria-hidden className="size-4 text-brand" />
          <p className="text-sm"><span className="font-semibold">Next step:</span> {steps[0].text} <span className="text-soft">in {steps[0].hackathon}</span></p>
          <Link href={`/organizer/${steps[0].hackathonId}`} className="ml-auto flex items-center gap-1 text-sm font-medium text-brand hover:underline">
            Open <ArrowRight aria-hidden className="size-4" />
          </Link>
        </div>
      )}

      <div className={TWO_COLUMNS}>
        <RecentSubmissions />
        <Card title="Evaluation status" description="All submissions by their current state.">
          {numbers.submissions > 0 ? <StatusDistribution reports={reports} /> : <Empty icon={Inbox}>No submissions yet.</Empty>}
          {numbers.compared > 0 && (
            <p className="mt-5 border-t border-line pt-4 text-sm text-soft">
              <span className="font-semibold text-ink">{numbers.agreed} of {numbers.compared}</span> compared projects had both AI totals within 5 marks.
            </p>
          )}
        </Card>
      </div>

      <div className={TWO_COLUMNS}>
        <Card title="Hackathon overview" flush>
          {hackathons.length === 0 ? <Empty icon={Inbox}>No hackathon yet.</Empty> : (
            <Table head={["Hackathon", "Status", "Submissions", "Deadline", "Rubric"]}>
              {hackathons.map((hackathon) => {
                const report = reports.find((item) => item.hackathon_id === hackathon.id);
                return (
                  <tr key={hackathon.id}>
                    <td className="min-w-48">
                      {role === "organizer"
                        ? <Link href={`/organizer/${hackathon.id}`} className={linkStyle}>{hackathon.title}</Link>
                        : <span className="font-medium">{hackathon.title}</span>}
                    </td>
                    <td><Badge status={hackathon.status} /></td>
                    <td className="tabular-nums text-soft">{report?.total_submissions ?? 0}</td>
                    <td className="whitespace-nowrap text-soft">{dateTime(hackathon.submission_deadline)}</td>
                    <td className="whitespace-nowrap text-soft">{hackathon.active_rubric ? `Version ${hackathon.active_rubric.version}` : "Not approved"}</td>
                  </tr>
                );
              })}
            </Table>
          )}
        </Card>
        <div className="space-y-6">
          <Card title="Pending reviews" description="These projects wait for a human evaluator.">
            {pending.length === 0 ? <p className="text-sm text-muted">Nothing is waiting.</p> : (
              <ul className="-my-1 divide-y divide-line">
                {pending.slice(0, 5).map((row) => (
                  <li key={row.submission_id}>
                    <Link href={row.review_id ? `/reviews/${row.review_id}` : `/submissions/${row.submission_id}`}
                      className="group flex items-center gap-3 py-2.5">
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium group-hover:text-brand">{row.project_title}</span>
                        <span className="block truncate text-xs text-muted">{row.reasons.map(reasonText).join(". ") || row.hackathon_title}</span>
                      </span>
                      <ArrowRight aria-hidden className="size-4 shrink-0 text-muted transition-transform group-hover:translate-x-0.5" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Activity entries={activity} />
        </div>
      </div>
    </>
  );
}

/** The newest handed-in projects. */
function RecentSubmissions() {
  const { data, error } = useApi<Page<Submission>>("/submissions?limit=100");
  const recent = (data?.items ?? [])
    .filter((item) => item.submitted_at)
    .sort((a, b) => (b.submitted_at ?? "").localeCompare(a.submitted_at ?? ""))
    .slice(0, 6);
  return (
    <Card title="Recent submissions" flush actions={<ButtonLink size="sm" href="/submissions">View all</ButtonLink>}>
      <Alert>{error}</Alert>
      {!data && !error && <div className="px-5 pb-5"><Skeleton className="h-48" /></div>}
      {data && recent.length === 0 && <Empty icon={Inbox}>No project has been handed in yet.</Empty>}
      {recent.length > 0 && (
        <Table head={["Project", "Hackathon", "Submitted", "Status"]}>
          {recent.map((item) => (
            <tr key={item.id}>
              <td className="min-w-44">
                <Link href={`/submissions/${item.id}`} className={linkStyle}>{item.project_title}</Link>
                <p className="text-xs text-muted">{item.team_name}</p>
              </td>
              <td className="min-w-40 text-soft">{item.hackathon_title}</td>
              <td className="whitespace-nowrap text-soft">{timeAgo(item.submitted_at!)}</td>
              <td><Badge status={item.status} /></td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

function Activity({ entries }: { entries: AuditEntry[] }) {
  return (
    <Card title="Recent activity" description="From the append-only audit log.">
      {entries.length === 0 && <p className="text-sm text-muted">Nothing has happened yet.</p>}
      <ol className="space-y-3">
        {entries.map((entry) => (
          <li key={entry.sequence_no} className="flex gap-3 text-sm">
            <span aria-hidden className={`mt-1.5 size-1.5 shrink-0 rounded-full ${entry.actor_type === "system" ? "bg-brand" : "bg-brand-2"}`} />
            <div className="min-w-0">
              <p className="font-medium">{label(entry.action)}</p>
              <p className="text-xs text-muted">{entry.actor_name ?? "System"} · {timeAgo(entry.created_at)}</p>
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function Placeholder() {
  return (
    <div role="status" className="space-y-6">
      <span className="sr-only">Loading…</span>
      <div className="grid grid-cols-2 gap-x-8 gap-y-6 xl:grid-cols-4">
        {[0, 1, 2, 3].map((index) => <Skeleton key={index} className="h-28" />)}
      </div>
      <div className={TWO_COLUMNS}>
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
    </div>
  );
}
