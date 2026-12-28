"use client";

import { useEffect, useState } from "react";
import { SlotMark } from "@/components/ui";

const RADIUS = 132;
const LIMIT = 5;
const WIDEST = 2.25; // radii: further apart, the lenses would leave the drawing
const RINGS = Array.from({ length: 13 }, (_, index) => 12 + index * 10);

const text = (value: number) => String(Math.round(value * 100) / 100);

/** Pulls the lenses into focus once, when the page opens. */
function useFocusPull(): number {
  const [blur, setBlur] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const start = performance.now();
    let frame = requestAnimationFrame(function draw(now) {
      const passed = Math.min(1, (now - start) / 1400);
      setBlur((1 - passed) ** 4);
      if (passed < 1) frame = requestAnimationFrame(draw);
    });
    return () => cancelAnimationFrame(frame);
  }, []);
  return blur;
}

/**
 * The rule of Dual Lens to try out. The distance between the lenses is the difference between the two
 * totals: at 5 marks, each lens just reaches the centre of the other one. These are example numbers;
 * the real decision is always made on the server.
 */
export function Rangefinder() {
  const [a, setA] = useState(82);
  const [b, setB] = useState(85);
  const blur = useFocusPull();
  const difference = Math.abs(a - b);
  const agreed = difference <= LIMIT;
  const half = (Math.min(WIDEST, difference / LIMIT + blur * 1.6) * RADIUS) / 2;
  const rise = Math.sqrt(Math.max(0, RADIUS ** 2 - half ** 2));
  const focused = blur < 0.02;

  return (
    <div className="on-frame overflow-hidden rounded-[1.75rem] bg-frame text-frame-ink">
      <svg viewBox="-300 -164 600 328" className="block w-full" fill="none" role="img"
        aria-label={`Evaluator A gives ${text(a)}, evaluator B gives ${text(b)}.`}>
        {([["var(--ring-a)", -half], ["var(--ring-b)", half]] as const).map(([stroke, x]) => (
          <g key={stroke} transform={`translate(${x} 0)`} stroke={stroke}>
            {RINGS.map((radius) => <circle key={radius} r={radius} strokeOpacity={0.55} />)}
            <circle r={RADIUS} strokeWidth={4} />
          </g>
        ))}
        {agreed && focused && (
          <g className="lens-overlap" style={{ animationDelay: "0s" }}>
            <path fill="#fff" d={`M0 ${-rise}A${RADIUS} ${RADIUS} 0 0 1 0 ${rise}A${RADIUS} ${RADIUS} 0 0 1 0 ${-rise}Z`} />
            <text y={16} textAnchor="middle" className="fill-[#14161c] text-[46px] font-semibold tracking-[-0.04em]">{text((a + b) / 2)}</text>
            <text y={42} textAnchor="middle" className="fill-[#474c57] text-[14px]">final score</text>
          </g>
        )}
        {!agreed && focused && <circle className="lens-overlap" style={{ animationDelay: "0s" }} r={17} fill="#14161c" stroke="#e0a23f" strokeWidth={5} />}
      </svg>
      <div className="grid gap-x-8 gap-y-5 px-6 pb-7 pt-1 sm:grid-cols-2 sm:px-9">
        <Slider slot="A" value={a} onChange={setA} />
        <Slider slot="B" value={b} onChange={setB} />
        <p role="status" className="min-h-12 text-[0.9375rem] leading-relaxed text-frame-soft sm:col-span-2">
          <span className="font-semibold text-frame-ink">{text(difference)} {difference === 1 ? "mark" : "marks"} apart.</span>{" "}
          {agreed ? "The fixed rule takes the mean of both totals." : "More than 5 is too far. A judge reads the project and decides."}
        </p>
      </div>
    </div>
  );
}

function Slider({ slot, value, onChange }: { slot: "A" | "B"; value: number; onChange: (value: number) => void }) {
  return (
    <label className="block">
      <span className="flex items-center justify-between text-sm">
        <span className="flex items-center gap-2.5"><SlotMark slot={slot} /> Evaluator {slot}</span>
        <span className="text-lg font-semibold tabular-nums">{text(value)}</span>
      </span>
      <input type="range" min={60} max={100} step={0.5} value={value} onChange={(event) => onChange(Number(event.target.value))}
        className="range mt-2.5 w-full" style={{ "--thumb": slot === "A" ? "var(--ring-a)" : "var(--ring-b)" } as React.CSSProperties} />
    </label>
  );
}
