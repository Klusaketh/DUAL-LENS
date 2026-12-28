"use client";

import Link from "next/link";
import { useState } from "react";
import { tooFarApart } from "@/dashboard/ScoreCells";
import { score } from "@/lib/format";
import type { ReportRow } from "@/types/api";

const SIZE = 440;
const LEFT = 54; // room for the labels below and on the left
const EDGE = 16;
const PLOT = SIZE - LEFT - EDGE;
const LIMIT = 5;

interface Mark {
  row: ReportRow;
  x: number;
  y: number;
}

/** Projects with the same two totals move a little along the diagonal, so every mark stays reachable. */
function placeMarks(rows: ReportRow[], place: (value: number) => number): Mark[] {
  const used = new Map<string, number>();
  return rows.map((row) => {
    const key = `${row.total_a}|${row.total_b}`;
    const same = used.get(key) ?? 0;
    used.set(key, same + 1);
    const shift = -same * 9;
    return { row, x: LEFT + place(Number(row.total_a)) + shift, y: EDGE + PLOT - place(Number(row.total_b)) - shift };
  });
}

/**
 * Every compared project as one mark: across the total of evaluator A, up the total of evaluator B.
 * Inside the band both totals are at most 5 marks apart.
 */
export function AgreementMap({ rows }: { rows: ReportRow[] }) {
  const [active, setActive] = useState<string | null>(null);
  const compared = rows.filter((row) => row.difference !== null);
  const totals = compared.flatMap((row) => [Number(row.total_a), Number(row.total_b)]);
  const low = Math.max(0, Math.floor((Math.min(...totals) - 6) / 10) * 10);
  const place = (value: number) => ((value - low) / (100 - low)) * PLOT;
  const step = low >= 50 ? 10 : 20;
  const ticks = Array.from({ length: Math.floor((100 - low) / step) + 1 }, (_, index) => 100 - index * step).reverse();
  const right = (value: number) => LEFT + place(value);
  const up = (value: number) => EDGE + PLOT - place(value);
  const band = [[low, low], [low + LIMIT, low], [100, 100 - LIMIT], [100, 100], [100 - LIMIT, 100], [low, low + LIMIT]]
    .map(([a, b]) => `${right(a)},${up(b)}`).join(" ");
  const marks = placeMarks(compared, place);
  const shown = marks.find((mark) => mark.row.submission_id === active);
  const apart = compared.filter(tooFarApart).length;

  return (
    <figure>
      <figcaption className="mb-3 flex flex-wrap gap-x-6 gap-y-2 text-[0.8125rem] text-soft">
        <span className="flex items-center gap-2"><svg aria-hidden width="14" height="14"><circle cx="7" cy="7" r="5" className="fill-ink" /></svg>{compared.length - apart} within 5 marks</span>
        <span className="flex items-center gap-2"><svg aria-hidden width="14" height="14"><path d="M7 1.2 12.8 7 7 12.8 1.2 7Z" className="fill-warning" /></svg>{apart} further apart</span>
      </figcaption>
      <div className="relative">
        <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="block w-full" role="group" aria-label="Totals of evaluator A and B for every compared project">
          <polygon points={band} className="fill-subtle" />
          {ticks.map((tick) => (
            <g key={tick} className="fill-muted stroke-line text-[12px] tabular-nums max-sm:text-[17px]">
              <path d={`M${right(tick)} ${EDGE}V${EDGE + PLOT}M${LEFT} ${up(tick)}H${LEFT + PLOT}`} strokeWidth="1" />
              <text x={right(tick)} y={EDGE + PLOT + 19} textAnchor="middle" stroke="none">{tick}</text>
              <text x={LEFT - 8} y={up(tick) + 4} textAnchor="end" stroke="none">{tick}</text>
            </g>
          ))}
          <g className="fill-soft text-[12px] font-medium max-sm:text-[17px]">
            <text x={LEFT + PLOT / 2} y={SIZE - 4} textAnchor="middle">Total of evaluator A</text>
            <text transform={`translate(12 ${EDGE + PLOT / 2}) rotate(-90)`} textAnchor="middle">Total of evaluator B</text>
          </g>
          {marks.map(({ row, x, y }) => {
            const far = tooFarApart(row);
            return (
              <Link key={row.submission_id} href={`/submissions/${row.submission_id}`} className="group outline-none"
                aria-label={`${row.project_title}: A ${score(row.total_a)}, B ${score(row.total_b)}, ${score(row.difference)} marks apart`}
                onPointerEnter={() => setActive(row.submission_id)} onPointerLeave={() => setActive(null)}
                onFocus={() => setActive(row.submission_id)} onBlur={() => setActive(null)}>
                <circle cx={x} cy={y} r="13" fill="transparent" className="group-focus-visible:stroke-brand" strokeWidth="2" />
                {far
                  ? <path d={`M${x} ${y - 7.5}l7.5 7.5-7.5 7.5-7.5-7.5Z`} className="fill-warning stroke-surface" strokeWidth="2" />
                  : <circle cx={x} cy={y} r="6.5" className="fill-ink stroke-surface" strokeWidth="2" />}
              </Link>
            );
          })}
        </svg>
        {shown && (
          <div className="pointer-events-none absolute z-10 w-max max-w-56 rounded-lg bg-ink px-3 py-2 text-xs text-surface shadow-popover"
            style={{
              left: `${(shown.x / SIZE) * 100}%`, top: `${(shown.y / SIZE) * 100}%`,
              transform: `translate(${shown.x > SIZE * 0.55 ? "calc(-100% - 14px)" : "14px"}, ${shown.y > SIZE * 0.6 ? "-100%" : "0"})`,
            }}>
            <p className="font-semibold">{shown.row.project_title}</p>
            <p className="mt-1 tabular-nums opacity-85">A {score(shown.row.total_a)}, B {score(shown.row.total_b)}</p>
            <p className="tabular-nums opacity-85">{score(shown.row.difference)} {score(shown.row.difference) === "1" ? "mark" : "marks"} apart</p>
          </div>
        )}
      </div>
    </figure>
  );
}
