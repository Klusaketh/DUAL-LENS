import { Lenses, type LensPair } from "@/components/Lenses";
import { score } from "@/lib/format";

/** The parts of a report row or of a stored verification that the lenses show. */
interface Compared {
  total_a: string | null;
  total_b: string | null;
  difference: string | null;
  decision: string | null;
  reasons: string[];
}

/** True when the engine reported that the two totals are too far apart. */
export const tooFarApart = (row: { reasons: string[] }) => row.reasons.includes("SCORE_DIFFERENCE_EXCEEDS_THRESHOLD");

/** Repeats what the engine stored. The browser never decides whether two scores agree. */
export function lensPair(row: Compared, decidedByPerson = false): LensPair {
  return {
    difference: row.difference,
    within: row.difference !== null && !tooFarApart(row),
    missing: (["A", "B"] as const).filter((slot) => (slot === "A" ? row.total_a : row.total_b) === null),
    person: decidedByPerson ? "decided" : row.decision === "manual_review_required" ? "waiting" : null,
  };
}

/** Both lenses at their distance, and the difference in marks. */
export function DifferenceCell({ row, status }: { row: Compared; status?: string }) {
  const apart = tooFarApart(row);
  return (
    <span className="flex items-center gap-2.5 whitespace-nowrap">
      <Lenses pair={lensPair(row, status === "manually_finalized")} />
      {row.difference === null ? (
        <span className="text-muted">–</span>
      ) : (
        <span className={`tabular-nums ${apart ? "font-semibold text-warning-ink" : "text-soft"}`}>
          {score(row.difference)}<span className="sr-only">{apart ? " marks, above the limit" : " marks, within the limit"}</span>
        </span>
      )}
    </span>
  );
}
