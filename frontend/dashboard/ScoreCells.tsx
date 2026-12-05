import { TriangleAlert } from "lucide-react";
import { score } from "@/lib/format";
import type { ReportRow } from "@/types/api";

/** True when the engine reported that the two totals are too far apart. */
export const tooFarApart = (row: ReportRow) => row.reasons.includes("SCORE_DIFFERENCE_EXCEEDS_THRESHOLD");

/** The difference of a report row, marked when it is above the allowed limit. */
export function DifferenceCell({ row }: { row: ReportRow }) {
  if (row.difference === null) return <span className="text-muted">–</span>;
  return tooFarApart(row) ? (
    <span className="inline-flex items-center gap-1 font-medium tabular-nums text-warning-ink">
      <TriangleAlert aria-hidden className="size-3.5 text-warning" /> {score(row.difference)}
    </span>
  ) : (
    <span className="tabular-nums text-soft">{score(row.difference)}</span>
  );
}
