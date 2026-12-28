"use client";

import { Award, Lightbulb, Plus, Printer, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Button, linkStyle, Loading } from "@/components/ui";
import { TeamAppeal } from "@/dashboard/Appeals";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { score } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { StudentReport } from "@/types/api";

function List({ icon: Icon, title, items }: { icon: LucideIcon; title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h3 className="font-semibold">{title}</h3>
      <ul className="mt-3 space-y-2.5 text-sm leading-relaxed text-soft">
        {items.map((text) => (
          <li key={text} className="flex gap-2.5"><Icon aria-hidden className="mt-[0.1875rem] size-4 shrink-0 text-muted" /> <span>{text}</span></li>
        ))}
      </ul>
    </div>
  );
}

/** Shown only after the organizer has released the results. */
export function StudentResult({ submissionId }: { submissionId: string }) {
  const { user } = useAuth();
  const router = useRouter();
  const certificate = useAction();
  const { data: report, error } = useApi<StudentReport>(`/reports/submissions/${submissionId}?include_feedback=true`);
  if (!report) return error ? <Alert look="info">{error}</Alert> : <Loading />;

  const openCertificate = () => certificate.run(async () => {
    const { id } = await api.post<{ id: string }>(`/reports/submissions/${submissionId}/certificate`);
    router.push(`/certificates/${id}`);
  });

  return (
    <section aria-label="Your result" className="rounded-xl border border-line bg-surface shadow-card">
      <div className="grid gap-x-14 gap-y-9 p-6 sm:p-8 lg:grid-cols-[17rem_1fr]">
        <div className="flex flex-col items-start">
          <h2 className="font-semibold">Your final score</h2>
          <p className="mt-3 flex items-baseline gap-2">
            <span className="text-[5rem] font-semibold leading-[0.85] tracking-[-0.055em] tabular-nums">{report.final_score_display}</span>
            <span className="text-muted">of 100</span>
          </p>
          <div className="mt-8 flex flex-wrap gap-2 print:hidden">
            <Button busy={certificate.busy} onClick={openCertificate}>{!certificate.busy && <Award aria-hidden className="size-4" />} Get my certificate</Button>
            <Button look="secondary" onClick={() => window.print()}><Printer aria-hidden className="size-4" /> Print</Button>
          </div>
          <p className="mt-3 text-[0.8125rem] leading-relaxed text-muted print:hidden">
            The certificate shows the name {user?.full_name}. Is it wrong? <Link href="/settings" className={linkStyle}>Change it first</Link>.
          </p>
          <div className="mt-2"><Alert>{certificate.error}</Alert></div>
        </div>
        <dl className="space-y-4 self-center text-sm">
          {report.criteria.map((item) => (
            <div key={item.criterion_key} className="grid grid-cols-[1fr_auto] items-baseline gap-x-4 gap-y-1.5">
              <dt className="font-medium">{item.name}</dt>
              <dd className="tabular-nums"><span className="font-semibold">{score(item.final_score)}</span> <span className="text-muted">of {score(item.max_score)}</span></dd>
              <dd aria-hidden className="col-span-2 h-2 overflow-hidden rounded-full bg-subtle">
                <span className="block h-full rounded-full bg-ink/80" style={{ width: `${(Number(item.final_score) / Number(item.max_score)) * 100}%` }} />
              </dd>
            </div>
          ))}
        </dl>
      </div>
      {report.judge_feedback && <div className="border-t border-line p-6 sm:px-8">
        <h3 className="font-semibold">Feedback from your judge</h3>
        <p className="mt-2 whitespace-pre-wrap break-words text-sm text-soft">{report.judge_feedback}</p>
      </div>}
      {(report.strengths.length > 0 || report.recommendations.length > 0 || report.weaknesses.length > 0 || report.missing_evidence.length > 0) && (
        <div className="grid gap-8 border-t border-line p-6 sm:p-8 md:grid-cols-2">
          <List icon={Plus} title="What was strong" items={report.strengths} />
          <List icon={Lightbulb} title="Areas to work on" items={report.weaknesses} />
          <List icon={Lightbulb} title="More evidence needed" items={report.missing_evidence} />
          <List icon={Lightbulb} title="What to improve" items={report.recommendations} />
          <p className="text-[0.8125rem] text-muted md:col-span-2">
            These notes use valid evaluations only. Your final marks are shown above.
          </p>
        </div>
      )}
      <div className="border-t border-line p-6 sm:px-8 print:hidden"><TeamAppeal submissionId={submissionId} /></div>
    </section>
  );
}
