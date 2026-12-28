/**
 * The signature of Dual Lens: two lenses, drawn to scale.
 *
 * The distance between the lenses is the difference between both totals. At exactly 5 marks, the edge of
 * each lens reaches the centre of the other one. Up to there the shared part is filled: both evaluators
 * see the same picture. Further apart it stays open. An amber dot in the middle means that a person decides.
 */

const LIMIT_IN_MARKS = 5;
const WIDEST = 2.3; // in radii: the lenses no longer touch, so a larger difference looks the same
const RESTING = 1.35; // where the lenses wait without two totals

export interface LensPair {
  /** The difference that the server calculated, for example "3.00". */
  difference: string | null;
  /** What the engine stored about the 5-mark limit. */
  within: boolean;
  /** The evaluators without a usable total. Their lens is only an outline. */
  missing: ("A" | "B")[];
  /** A person still has to decide, or has decided. */
  person: "waiting" | "decided" | null;
}

/** The distance between both centres, in radii. */
export function lensDistance(difference: string | null): number {
  return difference === null ? RESTING : Math.min(WIDEST, Number(difference) / LIMIT_IN_MARKS);
}

export function Lenses({ pair, radius: r = 11, className = "" }: { pair: LensPair; radius?: number; className?: string }) {
  const stroke = r > 30 ? 2.5 : 1.75;
  const half = (lensDistance(pair.difference) * r) / 2;
  const width = (2 + WIDEST) * r + 2 * stroke;
  const height = 2 * r + 2 * stroke;
  const rise = half < r ? Math.sqrt(r * r - half * half) : 0; // half the height of the shared part
  const lens = (slot: "A" | "B") => {
    const empty = pair.missing.includes(slot);
    const colour = slot === "A" ? "var(--color-eval-a)" : "var(--color-eval-b)";
    return (
      <circle
        className="lens" r={r} style={{ transform: `translateX(${slot === "A" ? -half : half}px)` }}
        fill={empty ? "none" : colour} fillOpacity={0.16} stroke={colour} strokeWidth={stroke}
        strokeOpacity={empty ? 0.6 : 1} strokeDasharray={empty ? `${r * 0.28} ${r * 0.24}` : undefined}
      />
    );
  };
  return (
    <svg aria-hidden viewBox={`${-width / 2} ${-height / 2} ${width} ${height}`} width={width} height={height}
      className={`shrink-0 text-ink ${className}`} fill="none">
      {lens("A")}
      {lens("B")}
      {pair.within && pair.difference !== null && rise > 0 && (
        <path className="lens-overlap" fill="currentColor"
          d={`M0 ${-rise}A${r} ${r} 0 0 1 0 ${rise}A${r} ${r} 0 0 1 0 ${-rise}Z`} />
      )}
      {pair.person && (
        // Hollow while a person has to decide, filled afterwards.
        <circle className="lens-overlap" r={r * 0.32} strokeWidth={stroke} stroke="var(--color-warning)"
          fill={pair.person === "decided" ? "var(--color-warning)" : "var(--color-surface)"} />
      )}
    </svg>
  );
}
