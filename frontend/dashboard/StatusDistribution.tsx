import { statusText } from "@/lib/format";
import type { HackathonReport, SubmissionStatus } from "@/types/api";

const PARTS: { statuses: SubmissionStatus[]; text?: string; colour: string }[] = [
  { statuses: ["auto_finalized"], colour: "bg-success" },
  { statuses: ["manually_finalized"], colour: "bg-brand-2" },
  { statuses: ["manual_review_required"], colour: "bg-warning" },
  { statuses: ["evaluating", "awaiting_verification"], text: "Evaluating", colour: "bg-brand" },
  { statuses: ["awaiting_evaluations"], text: "Waiting for evaluation", colour: "bg-[#a3a6a0]" },
  { statuses: ["draft"], colour: "bg-line-strong" },
  { statuses: ["failed"], colour: "bg-danger" },
];

/** One bar for all submissions, split by status. The list below names every part with its number. */
export function StatusDistribution({ reports }: { reports: HackathonReport[] }) {
  const parts = PARTS.map(({ statuses, text, colour }) => ({
    text: text ?? statusText(statuses[0]),
    colour,
    count: reports.reduce((sum, report) => sum + statuses.reduce((part, status) => part + report[status], 0), 0),
  })).filter((part) => part.count > 0);
  const total = parts.reduce((sum, part) => sum + part.count, 0);
  return (
    <div>
      <div aria-hidden className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
        {parts.map((part) => (
          <div key={part.text} title={`${part.text}: ${part.count}`} style={{ flexGrow: part.count }}
            className={`basis-0 transition-[flex-grow] duration-500 ${part.colour}`} />
        ))}
      </div>
      <dl className="mt-4 space-y-2.5 text-sm">
        {parts.map((part) => (
          <div key={part.text} className="flex items-center gap-2.5">
            <span aria-hidden className={`size-2.5 rounded-sm ${part.colour}`} />
            <dt className="flex-1 text-soft">{part.text}</dt>
            <dd className="font-medium tabular-nums">{part.count}</dd>
            <dd className="w-10 text-right text-xs tabular-nums text-muted">{Math.round((part.count / total) * 100)}%</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
