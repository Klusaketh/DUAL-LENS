"use client";

import { ChartScatter, ScanSearch } from "lucide-react";
import Link from "next/link";
import { ErrorState } from "@/components/ErrorState";
import { Lenses } from "@/components/Lenses";
import { ButtonLink, Card, Empty, linkStyle, Loading, SlotMark, Table } from "@/components/ui";
import { AgreementMap } from "@/dashboard/AgreementMap";
import { ranking } from "@/dashboard/overview";
import { lensPair } from "@/dashboard/ScoreCells";
import { count } from "@/dashboard/stages";
import { StatusDistribution } from "@/dashboard/StatusDistribution";
import { providerName, reasonText, score } from "@/lib/format";
import type { EventMetrics, HackathonReport } from "@/types/api";

/** What the evaluation of one hackathon shows as a whole. Nothing here changes a score. */
export function InsightsSection({ report, metrics }: {
  report: HackathonReport;
  metrics: { data: EventMetrics | null; failure: unknown; reload: () => Promise<void> };
}) {
  const { data } = metrics;
  const evaluated = report.submissions.filter((row) => row.decision !== null);
  if (evaluated.length === 0) {
    return <Card><Empty icon={ChartScatter} title="Nothing to compare yet">This page fills itself as soon as the first project is evaluated.</Empty></Card>;
  }
  if (!data) return metrics.failure ? <ErrorState failure={metrics.failure} onRetry={metrics.reload} /> : <Loading lines={6} />;
  const left = evaluated.length - data.comparable;
  return (
    <>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <Card title="Do the two evaluators agree?" description="Each mark is one project. Inside the grey band the totals are at most 5 marks apart.">
          {data.comparable > 0
            ? <AgreementMap rows={evaluated} />
            : <Empty icon={ChartScatter}>No project has two usable totals yet.</Empty>}
          {left > 0 && <p className="mt-3 text-[0.8125rem] text-muted">{count(left, "project is", "projects are")} not on the map, because an evaluator gave no usable total.</p>}
        </Card>
        <div className="space-y-6">
          <Card>
            <p className="text-[2.75rem] font-semibold leading-none tracking-[-0.04em] tabular-nums">
              {data.agreement_percent === null ? "–" : `${score(data.agreement_percent)}%`}
            </p>
            <p className="mt-2 text-sm text-soft">
              {data.agreed} of {count(data.comparable, "compared project")} within 5 marks. Agreement does not prove that a score is right.
            </p>
            <div className="mt-6 border-t border-line pt-5"><StatusDistribution reports={[report]} /></div>
          </Card>
          <Reasons flags={data.flags} total={evaluated.length} />
        </div>
      </div>
      <CriterionInsights data={data} />
      <Ranking report={report} />
      <Models models={data.models} />
      <Similarity hackathonId={report.hackathon_id} />
    </>
  );
}

function Reasons({ flags, total }: { flags: EventMetrics["flags"]; total: number }) {
  const sorted = Object.entries(flags).sort((a, b) => b[1] - a[1]);
  return (
    <Card title="Why projects went to a judge" description="A project can have more than one reason.">
      {sorted.length === 0 ? <p className="text-sm text-muted">No project needed a judge.</p> : (
        <ul className="space-y-3.5 text-sm">
          {sorted.map(([code, number]) => (
            <li key={code}>
              <p className="flex justify-between gap-4"><span className="text-soft">{reasonText(code)}</span><span className="font-medium tabular-nums">{number}</span></p>
              <span aria-hidden className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-subtle">
                <span className="block h-full rounded-full bg-warning" style={{ width: `${(number / total) * 100}%` }} />
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function Ranking({ report }: { report: HackathonReport }) {
  const places = ranking(report.submissions);
  const open = report.total_submissions - report.failed - report.draft - places.length;
  return (
    <Card flush title="Ranking" description={open > 0 ? `${count(open, "project has", "projects have")} no final result yet, so places can still change.` : "Every project has its final result."}>
      {places.length === 0 ? <Empty>No project has a final result yet.</Empty> : (
        <Table head={["Place", "Project", "Team", "Decided by", "Final"]}>
          {places.map(({ place, row }) => (
            <tr key={row.submission_id}>
              <td className={`w-20 text-lg font-semibold tabular-nums ${place <= 3 ? "" : "text-muted"}`}>{place}</td>
              <td className="min-w-48"><Link className={linkStyle} href={`/submissions/${row.submission_id}`}>{row.project_title}</Link></td>
              <td className="min-w-32 text-soft">{row.team_name}</td>
              <td className="whitespace-nowrap text-soft">
                <span className="flex items-center gap-2.5">
                  <Lenses radius={9} pair={lensPair(row, row.source === "manual")} />{row.source === "manual" ? "A judge" : "The 5-mark rule"}
                </span>
              </td>
              <td className="text-lg font-semibold tabular-nums">{score(row.final_score)}</td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

const number = (value: number | null) => (value === null ? "–" : value.toLocaleString("en"));

function Models({ models }: { models: EventMetrics["models"] }) {
  return (
    <Card flush title="AI usage" description="Costs are estimates from the prices set on the server. They are empty in mock mode and without prices.">
      <Table head={["Evaluator", "Model", "Answers", "Average time", "Tokens in", "Tokens out", "Estimated cost"]}>
        {[...models].sort((a, b) => b.provider.localeCompare(a.provider)).map((model) => (
          <tr key={`${model.provider}/${model.model}`}>
            <td className="whitespace-nowrap"><span className="flex items-center gap-2.5"><SlotMark slot={model.provider === "openai" ? "A" : "B"} /> {providerName(model.provider)}</span></td>
            <td className="font-mono text-xs text-soft">{model.model.startsWith("mock-") ? "Demo model" : model.model}</td>
            <td className="tabular-nums">{model.attempts}</td>
            <td className="tabular-nums">{model.average_ms === null ? "–" : `${(model.average_ms / 1000).toFixed(1)} s`}</td>
            <td className="tabular-nums">{number(model.input)}</td>
            <td className="tabular-nums">{number(model.output)}</td>
            <td className="tabular-nums">{model.estimated_usd === null ? "–" : `$${Number(model.estimated_usd).toFixed(2)}`}</td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}

/** The comparison reads every document and all code, so it has its own page and runs only on request. */
function Similarity({ hackathonId }: { hackathonId: string }) {
  return (
    <Card title="Similar projects" description="Compares the documents and the code of all projects of this hackathon. A high number is a reason to look, never a proof."
      actions={<ButtonLink href={`/reports/similarity/${hackathonId}`}><ScanSearch aria-hidden className="size-4" /> Compare projects</ButtonLink>} />
  );
}

function CriterionInsights({ data }: { data: EventMetrics }) {
  if (!data.by_criterion.length) return null;
  return (
    <Card title="Scores by criterion" description="Final results only. Each rubric version is shown separately.">
      <Table head={["Criterion", "Rubric", "Projects", "Average", "Lowest", "Highest", "Maximum"]}>
        {data.by_criterion.map((row, i) => (
          <tr key={i} className="tabular-nums">
            <td className="font-medium">{row.name}</td><td>v{row.version}</td><td>{row.count}</td>
            <td className="font-semibold">{score(row.average)}</td><td>{score(row.lowest)}</td>
            <td>{score(row.highest)}</td><td>{score(row.maximum)}</td>
          </tr>
        ))}
      </Table>
      <details className="mt-5 border-t border-line pt-4">
        <summary className="text-sm font-semibold text-brand">Compare evaluators with judges</summary>
        <p className="my-3 text-sm text-muted">Only projects decided by a judge with a valid evaluator score are included.
          A positive difference means the evaluator scored higher. These selected cases cannot establish fairness across all projects.</p>
        {data.judge_comparisons.length === 0 ? <p className="text-sm">No comparable human decisions yet.</p> :
          <Table head={["Criterion", "Evaluator", "Format", "Cases", "Mean difference", "Mean absolute difference"]}>
            {data.judge_comparisons.map((row, i) => (
              <tr key={i} className="tabular-nums">
                <td>{row.name} · v{row.version}</td><td>Evaluator {row.provider === "openai" ? "A" : "B"}
                  <span className="block text-xs text-muted">{row.model.startsWith("mock-") ? "Demo model" : row.model}</span></td>
                <td>{row.group}</td><td>{row.count}</td><td>{row.mean_difference}</td><td>{row.mean_absolute_difference}</td>
              </tr>
            ))}
          </Table>}
      </details>
    </Card>
  );
}
