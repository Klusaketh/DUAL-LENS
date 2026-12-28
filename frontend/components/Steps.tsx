import { Check } from "lucide-react";

export interface Step {
  name: string;
  done: boolean;
  /** One short fact below the name, for example "6 of 8 handed in". */
  detail?: string;
}

/** The stages of a process in order. The first one that is not done is the current one. */
export function Steps({ label, steps }: { label: string; steps: Step[] }) {
  const current = steps.findIndex((step) => !step.done);
  const crowded = steps.length > 5; // on phones, only the current name fits
  const now = steps[current];
  return (
    <>
      <ol aria-label={label} className="grid" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
        {steps.map((step, index) => {
          const active = index === current;
          return (
            <li key={step.name} aria-current={active ? "step" : undefined} className="relative flex flex-col items-center gap-2 text-center">
              {index > 0 && (
                <span aria-hidden className="absolute right-1/2 top-3.5 h-0.5 w-full bg-line">
                  <span className={`block h-full origin-left bg-ink transition-transform duration-500 ${steps[index - 1].done ? "scale-x-100" : "scale-x-0"}`} />
                </span>
              )}
              <span className={`relative z-10 flex size-7 items-center justify-center rounded-full text-xs font-semibold transition-colors duration-300 ${step.done ? "bg-ink text-surface" : active ? "bg-action text-white ring-4 ring-accent" : "border border-line-strong bg-surface text-muted"}`}>
                {step.done ? <Check aria-hidden className="size-3.5" strokeWidth={3} /> : index + 1}
              </span>
              <span className={`${crowded ? "max-sm:sr-only" : ""} px-0.5 text-xs leading-tight sm:text-[0.8125rem] ${step.done || active ? "font-medium text-ink" : "text-muted"}`}>
                {step.name}{step.done && <span className="sr-only"> (done)</span>}
                {step.detail && <span className="mt-0.5 hidden text-xs font-normal text-muted sm:block">{step.detail}</span>}
              </span>
            </li>
          );
        })}
      </ol>
      {crowded && now && (
        <p aria-hidden className="mt-3 text-center text-sm sm:hidden">
          <span className="text-muted">{current + 1} of {steps.length}</span> <span className="font-medium">{now.name}</span>{now.detail && <span className="text-muted">, {now.detail.toLowerCase()}</span>}
        </p>
      )}
    </>
  );
}
