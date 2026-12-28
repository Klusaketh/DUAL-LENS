"use client";

import { ArrowRight, CircleCheckBig, ClipboardCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, ButtonLink, Card, Empty, linkStyle, Loading, PageHeader, Stat, Table } from "@/components/ui";
import { allRows } from "@/dashboard/overview";
import { DifferenceCell } from "@/dashboard/ScoreCells";
import { useOverview } from "@/dashboard/useOverview";
import { RequireRole, useAuth } from "@/lib/auth";
import { reasonText, score } from "@/lib/format";

export default function HumanReviewsPage() {
  return (
    <RequireRole roles={["organizer", "admin"]}>
      <HumanReviews />
    </RequireRole>
  );
}

/** Projects where the AI results could not be used automatically. Assigned evaluators decide them. */
function HumanReviews() {
  const { user } = useAuth();
  const { data, error, failure, reload } = useOverview(user!.role);
  const [tab, setTab] = useState<"pending" | "decided">("pending");
  const header = <PageHeader title="Judge decisions" description="Projects that the 5-mark rule could not finalize, and what the judges decided." />;
  if (!data) return <>{header}{failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={6} />}</>;

  const rows = allRows(data.hackathons, data.reports);
  const pending = rows.filter((row) => row.status === "manual_review_required");
  const decided = rows.filter((row) => row.status === "manually_finalized");
  const shown = tab === "pending" ? pending : decided;

  return (
    <>
      {header}
      <Alert>{error}</Alert>
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 lg:max-w-xl">
        <Stat label="Waiting for a decision" icon={ClipboardCheck} value={pending.length} />
        <Stat label="Decided by a judge" icon={CircleCheckBig} value={decided.length} />
      </dl>
      <Card flush>
        <div role="tablist" aria-label="Reviews" className="flex gap-6 border-b border-line px-5 pt-3">
          {([["pending", `Pending (${pending.length})`], ["decided", `Decided (${decided.length})`]] as const).map(([key, text]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
              className={`-mb-px border-b-2 pb-2.5 text-sm font-medium transition-colors ${tab === key ? "border-ink text-ink" : "border-transparent text-muted hover:text-ink"}`}>
              {text}
            </button>
          ))}
        </div>
        {shown.length === 0 ? (
          <Empty icon={tab === "pending" ? CircleCheckBig : ClipboardCheck} title={tab === "pending" ? "Nothing is waiting" : "No decision yet"}>
            {tab === "pending" ? "Every evaluated project could be finalized, or is already decided." : "Decisions appear here."}
          </Empty>
        ) : (
          <Table className="[&_thead]:border-t-0" head={["Project", "A", "B", "Difference", "Reason", "Status", ""]}>
            {shown.map((row) => (
              <tr key={row.submission_id}>
                <td className="min-w-52">
                  <Link href={row.review_id ? `/reviews/${row.review_id}` : `/submissions/${row.submission_id}`} className={linkStyle}>{row.project_title}</Link>
                  <p className="text-xs text-muted">{row.team_name}, {row.hackathon_title}</p>
                </td>
                <td className="tabular-nums">{score(row.total_a)}</td>
                <td className="tabular-nums">{score(row.total_b)}</td>
                <td><DifferenceCell row={row} status={row.status} /></td>
                <td className="min-w-56 text-soft">{row.reasons.map(reasonText).join(". ") || "Sent by the organizer"}</td>
                <td><Badge status={row.status} text={tab === "decided" && row.final_score ? `Final ${score(row.final_score)}` : undefined} /></td>
                <td className="text-right">
                  {row.review_id && (
                    <ButtonLink size="sm" href={`/reviews/${row.review_id}`}>Open <ArrowRight aria-hidden className="size-3.5" /></ButtonLink>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
