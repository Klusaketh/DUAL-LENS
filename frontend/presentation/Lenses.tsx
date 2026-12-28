import { memo, useId } from "react";

/** Thin optical contours frame each reading. The centre stays clear at phone size. */
const Optics = memo(function Optics({ right }: { right: boolean }) {
  const id = useId().replace(/[^a-z0-9]/gi, "");
  const [edge, core, rim] = right ? ["#eaacff", "#733cff", "#c28aff"] : ["#68faff", "#1752ff", "#38baff"];
  return (
    <g transform={right ? "translate(445 195) scale(-1 1)" : "translate(235 195)"} style={{ mixBlendMode: "screen" }}>
      <defs>
        <linearGradient id={id + "edge"} x1="0%" y1="10%" x2="85%" y2="90%">
          <stop stopColor={edge} /><stop offset=".32" stopColor={core} />
          <stop offset=".57" stopColor={rim}/><stop offset=".83" stopColor={core}/><stop offset="1" stopColor={edge}/>
        </linearGradient>
        <radialGradient id={id + "glass"}>
          <stop stopColor={core} stopOpacity=".015"/><stop offset=".7" stopColor={core} stopOpacity=".06"/>
          <stop offset=".88" stopColor={rim} stopOpacity=".18"/><stop offset=".965" stopColor={core} stopOpacity=".42"/>
          <stop offset="1" stopColor={edge} stopOpacity=".07"/>
        </radialGradient>
      </defs>
      <circle r="149" fill={`url(#${id}glass)`} />
      <circle r="180" fill="none" stroke={rim} opacity=".5" strokeWidth="5" strokeDasharray=".7 9.57"/>
      <circle r="168" fill="none" stroke={rim} opacity=".25" strokeWidth=".8"/>
      <g fill="none" stroke={`url(#${id}edge)`} strokeWidth=".83">
        {Array.from({ length: 49 }, (_, i) => {
          const t = i / 48;
          return <ellipse key={i} rx={155 - t * 14} ry={150 - 42 * t}
            cx={12 * Math.sin(t * Math.PI * 2)} cy={7 * Math.sin(t * Math.PI)}
            transform={`rotate(${(right ? -1 : 1) * (t * 125 - 37)})`} opacity={.85 - .45 * t} />;
        })}
      </g>
      <circle r="149" stroke={edge} strokeWidth="1.1" opacity=".9" fill="none"/>
      <path d="M-148 -16 A149 149 0 0 1 -38 -144" stroke="white" strokeWidth="1.6" opacity=".88" fill="none"/>
      <g className="dl-orbit" transform={right ? "rotate(48)" : "rotate(-36)"}>
        <circle cx="-168" r="10" fill={rim} opacity=".16"/>
        <circle cx="-168" r="5" fill={rim}/><circle cx="-168" r="3" fill="#fff"/>
        <circle cx="168" r="3" fill={edge}/>
      </g>
    </g>
  );
});

export function Lenses({ a, b }: { a: string; b: string }) {
  return (
    <svg viewBox="0 0 680 390" className="dl-lenses" role="img"
      aria-label={`Evaluator A scored ${a}. Evaluator B ${b === "—" ? "did not respond" : "scored " + b}.`}>
      <g stroke="#9ebdff" opacity=".42">
        <path d="M8 195h36m592 0h36M340 1v25m0 338v25" strokeDasharray="2 4"/>
        <path d="M0 195h9m662 0h9M340 45v32m0 236v32"/>
      </g>
      <Optics right={false}/><Optics right />
      {[a,b].map((value, i) => (
        <g key={i} transform={i ? "translate(468 195)" : "translate(212 195)"} textAnchor="middle">
          <text y="-32" fill={i ? "#dbbaff" : "#8feaff"} fontWeight="540" letterSpacing=".15" fontSize="18">
            Evaluator {i ? "B" : "A"}
          </text>
          <text y="38" fontSize="70" letterSpacing="-3" fontWeight="590" fill="white">{value}</text>
        </g>
      ))}
    </svg>
  );
}
