/**
 * Two projects as two lenses: the more they have in common, the more they cover each other.
 * Apart at 0 %, one on top of the other at 100 %. The colours of the evaluators are not used here on purpose.
 */
export function Overlap({ percent, look, radius: r = 9, className = "" }: {
  percent: number;
  look: "low" | "medium" | "high";
  radius?: number;
  className?: string;
}) {
  const stroke = r > 30 ? 2 : 1.5;
  const half = r * (1 - Math.min(100, Math.max(0, percent)) / 100);
  const rise = Math.sqrt(Math.max(0, r * r - half * half));
  const width = 4 * r + 2 * stroke;
  const height = 2 * r + 2 * stroke;
  return (
    <svg aria-hidden viewBox={`${-width / 2} ${-height / 2} ${width} ${height}`} width={width} height={height}
      className={`shrink-0 ${className}`} fill="none">
      {rise > 0 && (
        <path fill={look === "low" ? "var(--color-line-strong)" : look === "medium" ? "var(--color-brand)" : "var(--color-warning)"}
          fillOpacity={look === "low" ? 0.7 : 0.85}
          d={half < 0.01 ? `M0 ${-r}A${r} ${r} 0 1 0 0 ${r}A${r} ${r} 0 1 0 0 ${-r}Z` : `M0 ${-rise}A${r} ${r} 0 0 1 0 ${rise}A${r} ${r} 0 0 1 0 ${-rise}Z`} />
      )}
      <circle cx={-half} r={r} stroke="var(--color-ink)" strokeWidth={stroke} strokeOpacity={0.75} />
      <circle cx={half} r={r} stroke="var(--color-ink)" strokeWidth={stroke} strokeOpacity={0.75} />
    </svg>
  );
}
