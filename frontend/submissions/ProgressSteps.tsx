import { Check } from "lucide-react";
import type { Submission, Team } from "@/types/api";

/** Where the team stands. Every step follows from stored data. */
export function ProgressSteps({ team, submission }: { team: Team | undefined; submission: Submission | undefined }) {
  const submitted = submission !== undefined && submission.status !== "draft" && submission.submitted_at !== null;
  const steps = [
    { name: "Team", done: team !== undefined },
    { name: "Project", done: submission !== undefined },
    { name: "Documents", done: (submission?.files.length ?? 0) > 0 },
    { name: "Submitted", done: submitted },
    { name: "Result", done: submission?.results_released ?? false },
  ];
  const current = steps.findIndex((step) => !step.done);
  return (
    <ol aria-label="Progress" className="grid grid-cols-5">
      {steps.map((step, index) => (
        <li key={step.name} aria-current={index === current ? "step" : undefined} className="relative flex flex-col items-center gap-2 text-center">
          {index > 0 && (
            <span aria-hidden className="absolute right-1/2 top-3.5 h-px w-full bg-line">
              <span className={`block h-full origin-left bg-brand transition-transform duration-500 ${steps[index - 1].done ? "scale-x-100" : "scale-x-0"}`} />
            </span>
          )}
          <span className={`relative flex size-7 items-center justify-center rounded-full text-xs font-semibold transition-colors duration-300 ${step.done ? "bg-brand text-white" : index === current ? "border-2 border-brand bg-surface text-brand" : "border border-line-strong bg-surface text-muted"}`}>
            {step.done ? <Check aria-hidden className="size-3.5" strokeWidth={3} /> : index + 1}
          </span>
          <span className={`text-xs sm:text-[0.8125rem] ${step.done || index === current ? "font-medium text-ink" : "text-muted"}`}>
            {step.name}{step.done && <span className="sr-only"> (done)</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}
