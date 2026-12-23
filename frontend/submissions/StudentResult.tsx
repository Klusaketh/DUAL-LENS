"use client";

import { Lightbulb, Plus, type LucideIcon } from "lucide-react";
import { Appeal } from "@/dashboard/EventInsights";
import { Alert, Loading } from "@/components/ui";
import { score } from "@/lib/format";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";
import type { StudentReport } from "@/types/api";

function List({ icon: Icon, title, items }: { icon: LucideIcon; title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h3 className="text-[0.8125rem] font-semibold">{title}</h3>
      <ul className="mt-2 space-y-1.5 text-sm text-soft">
        {items.map((text) => (
          <li key={text} className="flex gap-2">
            <Icon aria-hidden className="mt-[0.1875rem] size-3.5 shrink-0 text-muted" /> <span>{text}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Shown only after the organizer has released the results. */
export function StudentResult({ submissionId }: { submissionId: string }) {
  const certificate = useAction();
  const { data: report, error } = useApi<StudentReport>(`/reports/submissions/${submissionId}`);
  if (!report) return error ? <Alert look="info">{error}</Alert> : <Loading />;
  return (
    <section aria-label="Your result" className="rounded-xl border border-line bg-surface p-5 shadow-card sm:p-6">
      <div className="grid gap-8 lg:grid-cols-[auto_1fr] lg:gap-12">
        <div>
          <h2 className="text-[0.8125rem] font-medium text-muted">Your final score</h2>
          <p className="mt-1 flex items-baseline gap-1">
            <span className="text-5xl font-semibold tracking-tight tabular-nums">{report.final_score_display}</span>
            <span className="text-base text-muted">/ 100</span>
          </p>
        </div>
        <dl className="space-y-3 text-sm">
          {report.criteria.map((item) => (
            <div key={item.criterion_key} className="grid grid-cols-[minmax(7rem,12rem)_1fr_4.5rem] items-center gap-4">
              <dt className="text-soft">{item.name}</dt>
              <dd aria-hidden className="h-1.5 overflow-hidden rounded-full bg-subtle">
                <span className="block h-full rounded-full bg-brand" style={{ width: `${(Number(item.final_score) / Number(item.max_score)) * 100}%` }} />
              </dd>
              <dd className="text-right font-medium tabular-nums">{score(item.final_score)} <span className="font-normal text-muted">/ {score(item.max_score)}</span></dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="mt-6 grid gap-6 border-t border-line pt-5 md:grid-cols-2">
        <List icon={Plus} title="Strengths" items={report.strengths} />
        <List icon={Lightbulb} title="Recommendations" items={report.recommendations} />
      </div>
      <p className="mt-5 text-xs text-muted">
        Feedback texts are AI-generated. Every score was checked by fixed rules or decided by a human evaluator.
      </p>
      <button className="mt-4 text-sm text-brand print:hidden" onClick={() => window.print()}>Print or save as PDF</button>
      <div className="mt-4 space-y-2 print:hidden">
        <p className="text-xs text-muted">Anyone with this certificate link can verify your profile name, organization, event and issue date. Check your profile name before creating it.</p>
        <button disabled={certificate.busy} className="text-sm font-medium text-brand" onClick={() => certificate.run(async () => {
          const result = await api.post<{id:string}>("/reports/submissions/"+submissionId+"/certificate");
          location.assign("/certificates/"+result.id);
        })}>Create or open participation certificate</button>
        <Alert>{certificate.error}</Alert>
      </div>
      <Appeal id={submissionId} />
    </section>
  );
}
