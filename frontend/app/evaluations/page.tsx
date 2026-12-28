"use client";

import { ArrowRight, Columns2, Scale } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { FilterBar, FilterSelect, matches } from "@/components/FilterBar";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, ButtonLink, Card, Empty, linkStyle, Loading, PageHeader, Table } from "@/components/ui";
import { AgreementMap } from "@/dashboard/AgreementMap";
import { allRows } from "@/dashboard/overview";
import { DifferenceCell } from "@/dashboard/ScoreCells";
import { useOverview } from "@/dashboard/useOverview";
import { RequireRole, useAuth } from "@/lib/auth";
import { score } from "@/lib/format";

const VIEWS = [
  { value: "", text: "All results" },
  { value: "auto_finalized", text: "Auto-finalized" },
  { value: "manual_review_required", text: "Waits for a judge" },
  { value: "manually_finalized", text: "Decided by a judge" },
  { value: "running", text: "Evaluating" },
  { value: "failed", text: "Failed" },
];

export default function EvaluationsPage() {
  return (
    <RequireRole roles={["organizer", "admin"]}>
      <Evaluations />
    </RequireRole>
  );
}

function Evaluations() {
  const { user } = useAuth();
  const { data, error, failure, reload } = useOverview(user!.role);
  const [search, setSearch] = useState("");
  const [view, setView] = useState("");
  const header = <PageHeader title="Evaluations" description="Both AI totals of every evaluated project, and what the 5-mark rule made of them." />;
  if (!data) return <>{header}{failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={6} />}</>;

  const rows = allRows(data.hackathons, data.reports).filter((row) => !["draft", "awaiting_evaluations"].includes(row.status));
  const shown = rows.filter((row) =>
    matches(search, row.project_title, row.team_name, row.hackathon_title)
    && (!view || row.status === view || (view === "running" && ["evaluating", "awaiting_verification"].includes(row.status))));
  const compared = rows.filter((row) => row.difference !== null);

  return (
    <>
      {header}
      <Alert>{error}</Alert>
      {compared.length > 0 && (
        <Card title="Do the two evaluators agree?" description="Each mark is one project. Inside the grey band the totals are at most 5 marks apart.">
          <div className="max-w-[34rem]"><AgreementMap rows={compared} /></div>
        </Card>
      )}
      <Card flush title={`${shown.length} of ${rows.length} evaluated projects`}>
        <FilterBar search={search} onSearch={setSearch} placeholder="Search project, team or hackathon">
          <FilterSelect label="Result" value={view} onChange={setView} options={VIEWS} />
        </FilterBar>
        {rows.length === 0 && (
          <Empty icon={Scale} title="Nothing evaluated yet">Start an evaluation on a hackathon page after the submission deadline.</Empty>
        )}
        {rows.length > 0 && shown.length === 0 && <Empty icon={Columns2} title="No project matches">Change the search or the filter.</Empty>}
        {shown.length > 0 && (
          <Table head={["Project", "Evaluator A", "Evaluator B", "Difference", "Decision", "Final", ""]}>
            {shown.map((row) => (
              <tr key={row.submission_id}>
                <td className="min-w-52">
                  <Link href={`/submissions/${row.submission_id}`} className={linkStyle}>{row.project_title}</Link>
                  <p className="text-xs text-muted">{row.team_name}, {row.hackathon_title}</p>
                </td>
                <td className="font-medium tabular-nums">{score(row.total_a)}</td>
                <td className="font-medium tabular-nums">{score(row.total_b)}</td>
                <td><DifferenceCell row={row} status={row.status} /></td>
                <td><Badge status={row.status} /></td>
                <td className="font-semibold tabular-nums">{score(row.final_score)}</td>
                <td className="text-right">
                  <ButtonLink size="sm" href={`/submissions/${row.submission_id}`}>Compare <ArrowRight aria-hidden className="size-3.5" /></ButtonLink>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
