/**
 * Two sets of fine rings, one for each lens. Where they cross, they form the pattern that real lenses
 * show when they lie on top of each other. Decoration only, so screen readers skip it.
 */
export function Rings({ distance, count = 26, gap = 9, strokeWidth = 1.1, className = "" }: {
  /** Between both centres, in drawing units. The drawing is 600 wide and 600 high. */
  distance: number;
  count?: number;
  gap?: number;
  strokeWidth?: number;
  className?: string;
}) {
  const rings = Array.from({ length: count }, (_, index) => (index + 1) * gap);
  return (
    <svg aria-hidden viewBox="-300 -300 600 600" className={`overflow-visible ${className}`} fill="none" strokeWidth={strokeWidth}>
      {([["var(--ring-a)", -1], ["var(--ring-b)", 1]] as const).map(([stroke, side]) => (
        <g key={side} className="lens" stroke={stroke} style={{ transform: `translateX(${(side * distance) / 2}px)` }}>
          {rings.map((radius) => <circle key={radius} r={radius} />)}
        </g>
      ))}
    </svg>
  );
}
