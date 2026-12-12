"use client";

import { ScanSearch } from "lucide-react";
import Link from "next/link";
import { Alert, Card, Empty, Loading, Table, linkStyle } from "@/components/ui";
import { useApi } from "@/lib/hooks";
import type { SimilarityPair, SimilaritySide, SimilarityReport } from "@/types/api";

const LEVEL_LOOKS: Record<string, string> = {
  high: "bg-danger-bg text-danger-ink",
  medium: "bg-warning-bg text-warning-ink",
  low: "bg-subtle text-soft",
  none: "bg-subtle text-muted",
};

/** Similar documents and code inside one hackathon. Organizers and admins only; never proof. */
export function SimilaritySection({ hackathonId }: { hackathonId: string }) {
  const { data: report, error } = useApi<SimilarityReport>(`/reports/hackathons/${hackathonId}/similarity`);
  if (!report) return error ? <Alert>{error}</Alert> : <Loading lines={4} />;
  const worth = report.pairs.filter((pair) => pair.document_level !== "low" || !["low", "none"].includes(pair.code_level));

  return (
    <div className="space-y-6">
      <Alert look="info">{report.notice}</Alert>
      <Card
        flush
        title="Similarity check"
        description={`${report.submissions_compared} submitted projects and ${report.repositories_compared} repositories compared. ${report.method}`}
      >
        {report.pairs.length === 0 ? (
          <Empty icon={ScanSearch} title="Nothing to compare yet">At least two submitted projects are needed.</Empty>
        ) : (
          <Table head={["Project", "Compared with", "Documents", "Code", "Shared passages"]}>
            {report.pairs.map((pair) => <PairRow key={`${pair.submission_a.submission_id}-${pair.submission_b.submission_id}`} pair={pair} />)}
          </Table>
        )}
      </Card>
      {report.pairs.length > 0 && worth.length === 0 && (
        <p className="text-sm text-muted">No pair reaches the medium level. That is the usual result.</p>
      )}
    </div>
  );
}

function PairRow({ pair }: { pair: SimilarityPair }) {
  return (
    <tr>
      <td className="min-w-44"><Side side={pair.submission_a} /></td>
      <td className="min-w-44"><Side side={pair.submission_b} /></td>
      <td><Level value={pair.document_similarity} level={pair.document_level} /></td>
      <td><Level value={pair.code_similarity} level={pair.code_level} /></td>
      <td className="min-w-64 max-w-md">
        {pair.shared_passages.length === 0 ? <span className="text-muted">–</span> : (
          <details>
            <summary className="cursor-pointer text-[0.8125rem] font-medium text-brand">
              {pair.shared_passages.length} word-for-word {pair.shared_passages.length === 1 ? "passage" : "passages"}
            </summary>
            <ul className="mt-2 space-y-1.5">
              {pair.shared_passages.map((text, index) => (
                <li key={index} className="rounded-md bg-canvas px-2 py-1.5 text-xs leading-relaxed text-soft">“{text}”</li>
              ))}
            </ul>
          </details>
        )}
      </td>
    </tr>
  );
}

function Side({ side }: { side: SimilaritySide }) {
  return (
    <>
      <Link className={linkStyle} href={`/submissions/${side.submission_id}`}>{side.project_title}</Link>
      <p className="text-xs text-muted">{side.team_name} · <span className="font-mono">{side.anonymous_code}</span></p>
    </>
  );
}

function Level({ value, level }: { value: number | null; level: string }) {
  if (value === null) return <span className="text-xs text-muted">no code</span>;
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium tabular-nums ${LEVEL_LOOKS[level]}`}>
      {Math.round(value * 100)}% <span className="font-normal capitalize">{level}</span>
    </span>
  );
}
