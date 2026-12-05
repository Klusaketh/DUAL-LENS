import { Check, UserRound } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { isAgreement } from "@/dashboard/overview";
import { score } from "@/lib/format";
import type { ReportRow } from "@/types/api";

const MAX_ROWS = 10;

/** Both totals of each project on one scale. The line between them is the disagreement. */
export function AgreementChart({ rows }: { rows: ReportRow[] }) {
  const pairs = rows.filter((row) => row.difference !== null).slice(0, MAX_ROWS);
  const lowest = Math.min(...pairs.flatMap((row) => [Number(row.total_a), Number(row.total_b)]));
  const start = Math.max(0, Math.floor((lowest - 2) / 10) * 10);
  const size = start < 50 ? 20 : 10;
  const ticks = Array.from({ length: Math.floor((100 - start) / size) + 1 }, (_, index) => 100 - index * size);
  const place = (value: string | number) => `${((Number(value) - start) / (100 - start)) * 100}%`;

  return (
    <figure>
      <figcaption className="mb-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-soft">
        <span className="flex items-center gap-2"><MarkA /> Evaluator A</span>
        <span className="flex items-center gap-2"><MarkB /> Evaluator B</span>
        <span className="flex items-center gap-2"><Check aria-hidden className="size-3.5 text-success" /> within 5 marks</span>
        <span className="flex items-center gap-2"><UserRound aria-hidden className="size-3.5 text-warning" /> more than 5 marks apart</span>
      </figcaption>
      <div className="grid grid-cols-[minmax(6.5rem,12rem)_1fr_3rem] gap-x-4 text-sm">
        {pairs.map((row) => {
          const aIsLower = Number(row.total_a) <= Number(row.total_b);
          const [low, high] = aIsLower ? [row.total_a!, row.total_b!] : [row.total_b!, row.total_a!];
          const agreed = isAgreement(row);
          return (
            <Link
              key={row.submission_id}
              href={`/submissions/${row.submission_id}`}
              aria-label={`${row.project_title}: A ${score(row.total_a)}, B ${score(row.total_b)}, difference ${score(row.difference)}, ${agreed ? "within the limit" : "too far apart"}`}
              className="group col-span-3 grid min-h-10 grid-cols-subgrid items-center rounded-md transition-colors hover:bg-canvas"
            >
              <span className="truncate pl-1 text-soft group-hover:text-ink">{row.project_title}</span>
              <span className="relative h-10">
                {ticks.map((tick) => <span key={tick} className="absolute inset-y-0 w-px bg-line" style={{ left: place(tick) }} />)}
                <span className={`absolute top-1/2 h-0.5 -translate-y-1/2 ${agreed ? "bg-line-strong" : "bg-warning"}`}
                  style={{ left: place(low), width: `calc(${place(high)} - ${place(low)})` }} />
                <Mark left={place(row.total_a!)} text={`A ${score(row.total_a)}`} side={aIsLower ? "left" : "right"}><MarkA /></Mark>
                <Mark left={place(row.total_b!)} text={`B ${score(row.total_b)}`} side={aIsLower ? "right" : "left"}><MarkB /></Mark>
              </span>
              <span className="flex items-center justify-end gap-1.5 pr-1 tabular-nums">
                {score(row.difference)}
                {agreed ? <Check aria-hidden className="size-3.5 text-success" /> : <UserRound aria-hidden className="size-3.5 text-warning" />}
              </span>
            </Link>
          );
        })}
        <span />
        <span aria-hidden className="relative mt-1 h-5 text-xs tabular-nums text-muted">
          {ticks.map((tick) => <span key={tick} className="absolute -translate-x-1/2" style={{ left: place(tick) }}>{tick}</span>)}
        </span>
        <span className="mt-1 pr-1 text-right text-xs text-muted">Diff.</span>
      </div>
    </figure>
  );
}

/** A is a ring and B a small square inside it, so both stay visible when the scores are equal. */
const MarkA = () => <span className="block size-3.5 rounded-full border-[2.5px] border-eval-a bg-surface" />;
const MarkB = () => <span className="block size-2.5 rotate-45 rounded-[2px] bg-eval-b" />;

function Mark({ left, text, side, children }: { left: string; text: string; side: "left" | "right"; children: ReactNode }) {
  return (
    <span className="absolute top-1/2 flex -translate-x-1/2 -translate-y-1/2 items-center justify-center" style={{ left }}>
      {children}
      <span className={`pointer-events-none absolute whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-xs text-white opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100 ${side === "left" ? "right-full mr-2" : "left-full ml-2"}`}>
        {text}
      </span>
    </span>
  );
}
