import type { ReactNode } from "react";
import { Steps } from "@/components/Steps";
import type { EventProgress } from "@/dashboard/stages";

/** All stages of a hackathon and the one thing to do next. */
export function EventStages({ progress, children }: { progress: EventProgress; children?: ReactNode }) {
  return (
    <section aria-label="Progress of this hackathon" className="rounded-xl border border-line bg-surface shadow-card">
      <div className="px-2 pb-5 pt-6 sm:px-5"><Steps label="Stages" steps={progress.stages} /></div>
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 border-t border-line px-5 py-4">
        <div className="min-w-0 flex-1 basis-80">
          <h2 className="text-base font-semibold tracking-tight">{progress.title}</h2>
          <p className="mt-0.5 max-w-[38rem] text-sm text-soft">{progress.help}</p>
        </div>
        {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
      </div>
    </section>
  );
}
