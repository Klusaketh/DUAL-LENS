import { score } from "@/lib/format";
import type { Rubric } from "@/types/api";

/** The criteria of one rubric version: what is measured and how much it counts. */
export function RubricTable({ rubric, guidance = false }: { rubric: Rubric; guidance?: boolean }) {
  const total = Number(rubric.total_max_score) || 100;
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-y border-line bg-canvas text-xs text-muted">
          <tr>
            <th scope="col" className="py-2.5 pl-5 pr-4 font-medium">Criterion</th>
            <th scope="col" className="hidden w-40 py-2.5 pr-4 font-medium sm:table-cell">Weight</th>
            <th scope="col" className="w-24 py-2.5 pr-5 text-right font-medium">Max marks</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rubric.criteria.map((criterion) => {
            const share = (Number(criterion.max_score) / total) * 100;
            return (
              <tr key={criterion.id} className="align-top">
                <td className="py-3 pl-5 pr-4">
                  <p className="font-medium">{criterion.name}</p>
                  <p className="mt-0.5 text-[0.8125rem] text-soft">{criterion.description}</p>
                  {guidance && (
                    <p className="mt-1.5 text-xs leading-relaxed text-muted">
                      <span className="font-medium text-soft">Guidance for both evaluators: </span>{criterion.evaluation_guidance}
                    </p>
                  )}
                </td>
                <td className="hidden py-3.5 pr-4 sm:table-cell">
                  <span className="flex items-center gap-2">
                    <span aria-hidden className="h-1.5 flex-1 overflow-hidden rounded-full bg-subtle">
                      <span className="block h-full rounded-full bg-ink/70" style={{ width: `${share}%` }} />
                    </span>
                    <span className="w-9 text-right text-xs tabular-nums text-muted">{Math.round(share)}%</span>
                  </span>
                </td>
                <td className="py-3 pr-5 text-right font-semibold tabular-nums">{score(criterion.max_score)}</td>
              </tr>
            );
          })}
        </tbody>
        <tfoot className="border-t border-line">
          <tr>
            <td className="py-3 pl-5 pr-4 font-medium">Total</td>
            <td className="hidden sm:table-cell" />
            <td className="py-3 pr-5 text-right font-semibold tabular-nums">{score(rubric.total_max_score)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
