"use client";

import { Download, RefreshCw, ScanSearch } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Empty, linkStyle, PageHeader, Skeleton, Table, type Crumb } from "@/components/ui";
import { api, LONG_TIMEOUT_MS } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction, useApi } from "@/lib/hooks";
import {
  codeNote, comparedText, LEVEL_STATUS, LEVEL_TEXT, percent, quietText, REVIEW_STATUS, REVIEW_TEXT, strength, textNote,
} from "@/lib/similarity";
import { Overlap } from "@/similarity/Overlap";
import { StarterProjectCard } from "@/similarity/StarterProjectCard";
import type { Hackathon, SimilarityReport, SimilarPair } from "@/types/api";

/** Which projects of a hackathon have something in common, what was compared, and what this cannot find. */
export function SimilarityPanel({ hackathonId }: { hackathonId: string }) {
  const { user } = useAuth();
  const isOwner = user?.role === "organizer";
  const hackathon = useApi<Hackathon>(`/hackathons/${hackathonId}`);
  const { data, failure, reload } = useApi<SimilarityReport>(`/reports/hackathons/${hackathonId}/similarity`, undefined, LONG_TIMEOUT_MS);
  const { busy, error, run } = useAction();
  const title = hackathon.data?.title;
  const breadcrumbs: Crumb[] = isOwner && title
    ? [{ href: "/organizer/hackathons", text: "Hackathons" }, { href: `/organizer/${hackathonId}`, text: title }]
    : [{ href: "/reports", text: "Reports" }];

  return (
    <>
      <PageHeader breadcrumbs={breadcrumbs} title="Similar projects"
        description={`${title ? `${title}. ` : ""}A high number is a reason to look, never a proof. It changes no score.`}
        actions={data && data.pairs.length > 0 && (
          <>
            <Button look="secondary" busy={busy} onClick={() => run(reload)}>{!busy && <RefreshCw aria-hidden className="size-4" />} Compare again</Button>
            <Button look="secondary" disabled={busy}
              onClick={() => run(() => api.download(`/reports/hackathons/${hackathonId}/similarity.csv`, `${title ?? "hackathon"} similarity.csv`, LONG_TIMEOUT_MS))}>
              <Download aria-hidden className="size-4" /> CSV
            </Button>
          </>
        )} />
      <Alert>{error}</Alert>
      {!data && (failure ? <ErrorState failure={failure} onRetry={reload} /> : <Comparing />)}
      {data && (
        <>
          <Pairs report={data} hackathonId={hackathonId} />
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Compared report={data} />
            <div className="space-y-6">
              <StarterProjectCard hackathonId={hackathonId} canChange={isOwner} onChange={reload} />
              <Limits sentences={data.limitations} />
            </div>
          </div>
        </>
      )}
    </>
  );
}

function Comparing() {
  return (
    <div role="status" className="space-y-3">
      <p className="text-sm text-soft">Comparing every project with every other one. With many projects this takes up to a minute.</p>
      <Skeleton className="h-64" />
    </div>
  );
}

function Pairs({ report, hackathonId }: { report: SimilarityReport; hackathonId: string }) {
  const [all, setAll] = useState(false);
  const notable = report.pairs.filter((pair) => pair.level !== "low");
  const shown = all ? report.pairs : notable;
  const { high, medium } = report.levels;
  if (report.coverage.projects < 2) {
    return <Card><Empty icon={ScanSearch} title="Nothing to compare yet">At least two handed-in projects are needed.</Empty></Card>;
  }
  return (
    <Card flush title={high + medium === 0 ? "No pair stands out" : `${high + medium} ${high + medium === 1 ? "pair is" : "pairs are"} worth a look`}
      description={high + medium === 0 ? quietText(report.pairs, report.coverage) : `${comparedText(report.coverage)}: ${high} high, ${medium} medium, the rest low.`}
      actions={report.pairs.length > notable.length && (
        <Button look="ghost" size="sm" aria-pressed={all} onClick={() => setAll(!all)}>{all ? "Hide low numbers" : "Show low numbers too"}</Button>
      )}>
      {shown.length > 0 && (
        <Table head={["Projects", "Similarity", "Documents", "Slides", "README", "Code", "Equal files", "Looked at"]}>
          {shown.map((pair) => <PairRow key={pair.first.id + pair.second.id} pair={pair} hackathonId={hackathonId} />)}
        </Table>
      )}
    </Card>
  );
}

function PairRow({ pair, hackathonId }: { pair: SimilarPair; hackathonId: string }) {
  const status = pair.review?.status ?? "open";
  return (
    <tr>
      <td className="min-w-56">
        <div className="flex items-center gap-3.5">
          <Overlap percent={strength(pair)} look={pair.level} />
          <span>
            <Link className={linkStyle} href={`/reports/similarity/${hackathonId}/${pair.first.id}/${pair.second.id}`}>
              {pair.first.title} <span className="font-normal text-muted">and</span> {pair.second.title}
            </Link>
            <span className="mt-0.5 block text-xs text-muted">{pair.first.team} and {pair.second.team}</span>
          </span>
        </div>
      </td>
      <td><Badge status={LEVEL_STATUS[pair.level]} text={LEVEL_TEXT[pair.level]} /></td>
      {[pair.documents, pair.presentation, pair.readme].map((text, index) => (
        <td key={index} className="whitespace-nowrap">{text ? <Number value={text.same_words} note={textNote(text)} /> : <NotCompared />}</td>
      ))}
      <td className="whitespace-nowrap">{pair.code ? <Number value={Math.max(pair.code.of_first, pair.code.of_second)} note={codeNote(pair.code)} /> : <NotCompared />}</td>
      <td className="tabular-nums">{pair.equal_documents + pair.equal_files}</td>
      <td><Badge status={REVIEW_STATUS[status]} text={REVIEW_TEXT[status]} /></td>
    </tr>
  );
}

function Number({ value, note }: { value: number; note: string }) {
  return (
    <>
      <span className="font-medium tabular-nums">{percent(value)}</span>
      <span className="block text-xs text-muted">{note}</span>
    </>
  );
}

/** One of the two projects has nothing of this kind. That is unknown, not 0%. */
const NotCompared = () => <span className="block w-14 whitespace-normal text-xs text-muted">not compared</span>;

function Compared({ report }: { report: SimilarityReport }) {
  const { coverage, not_counted: ignored } = report;
  const files = (value: number) => value.toLocaleString("en");
  const rows: [string, string][] = [
    ["Projects", files(coverage.projects)],
    ["Projects with enough text", files(coverage.with_text)],
    ["Projects with readable code", files(coverage.with_code)],
    ["Pairs that could be compared", `${files(coverage.compared)} of ${files(coverage.pairs)}`],
    ["Code files compared", `${files(coverage.code_files_read)} of ${files(coverage.code_files)}`],
  ];
  const left: [string, string][] = [
    ["Code of the starter project", ignored.starter_project ? "not counted" : "none given"],
    ["Code that more than half of the projects have", ignored.common_code ? `${files(ignored.common_code)} pieces not counted` : "none"],
    ["Text that more than half of the projects have", ignored.common_passages ? `${files(ignored.common_passages)} passages not counted` : "none"],
    ["Files that more than half of the projects have", ignored.common_files ? `${files(ignored.common_files)} not counted` : "none"],
    ["The problem statement and the rubric", "not counted"],
    ["Installed packages and files made by a tool", "not counted"],
  ];
  return (
    <Card title="What was compared">
      <Rows rows={rows} />
      <h3 className="mt-5 text-[0.8125rem] font-semibold">What was left out</h3>
      <Rows rows={left} />
    </Card>
  );
}

function Rows({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="mt-1 divide-y divide-line text-sm">
      {rows.map(([name, value]) => (
        <div key={name} className="flex items-baseline justify-between gap-6 py-2">
          <dt className="text-soft">{name}</dt>
          <dd className="text-right font-medium tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Limits({ sentences }: { sentences: string[] }) {
  return (
    <Card title="What this check cannot tell you">
      <ul className="list-disc space-y-1.5 pl-4 text-sm leading-relaxed text-soft marker:text-line-strong">
        {sentences.map((sentence) => <li key={sentence}>{sentence}</li>)}
      </ul>
    </Card>
  );
}
