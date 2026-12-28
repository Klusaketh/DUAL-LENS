"use client";

import { CircleCheckBig, ClipboardCheck, Hourglass } from "lucide-react";
import Link from "next/link";
import { Alert, Badge, ButtonLink, Card, Empty, linkStyle, Loading, PageHeader, Stat, Table } from "@/components/ui";
import { DifferenceCell } from "@/dashboard/ScoreCells";
import { InvitationNotice } from "@/dashboard/Workspaces";
import { RequireRole, useAuth } from "@/lib/auth";
import { dateTime, reasonText, score, timeAgo } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { Page, PendingReview, Submission, Verification } from "@/types/api";

export default function ReviewCenterPage() {
  return (
    <RequireRole roles={["evaluator"]}>
      <ReviewCenter />
    </RequireRole>
  );
}

function ReviewCenter() {
  const { user } = useAuth();
  const pending = useApi<Page<PendingReview>>("/reviews/pending", () => 10_000);
  const decided = useApi<Page<Submission>>("/submissions?status=manually_finalized&limit=100", () => 15_000);
  const queue = pending.data?.items ?? [];
  const oldest = queue.reduce<string | null>((first, item) => (!first || item.created_at < first ? item.created_at : first), null);

  return (
    <>
      <PageHeader
        title={`Welcome back, ${user?.full_name.split(" ")[0] ?? ""}`}
        description="The 5-mark rule could not finalize these projects. Read both evaluations, then give your own scores and a reason."
      />
      <InvitationNotice />
      <dl className="grid grid-cols-2 gap-x-8 gap-y-6 lg:grid-cols-3">
        <Stat label="Waiting for your decision" icon={ClipboardCheck} value={pending.data ? queue.length : "–"} />
        <Stat label="Decided by judges" icon={CircleCheckBig} value={decided.data ? decided.data.items.length : "–"} note="In your hackathons" />
        <Stat label="Oldest waiting" icon={Hourglass} value={oldest ? timeAgo(oldest) : "–"} />
      </dl>
      {queue.length > 0 && <details className="rounded-xl border border-line bg-surface px-5 py-4 shadow-card">
        <summary className="text-sm font-semibold">How to review a project</summary>
        <ol className="mt-3 grid gap-3 text-sm text-soft md:grid-cols-3">
          <li><strong className="block text-ink">1 · Check the evidence</strong>Read the referral reason and check the quoted material against the source.</li>
          <li><strong className="block text-ink">2 · Score independently</strong>Use the approved rubric. You can try different scores before saving.</li>
          <li><strong className="block text-ink">3 · Explain and confirm</strong>Keep the internal reason separate from team feedback. A saved result is locked.</li>
        </ol>
      </details>}
      <Card flush title="Waiting for a decision" description="Team names are hidden while you judge.">
        <div className="px-5"><Alert>{pending.error}</Alert></div>
        {!pending.data && !pending.error && <div className="px-5 pb-5"><Loading /></div>}
        {pending.data && queue.length === 0 && (
          <Empty icon={CircleCheckBig} title="Nothing is waiting for you">A project appears here as soon as it needs a person.</Empty>
        )}
        {queue.length > 0 && (
          <Table head={["Project", "A", "B", "Difference", "Why a judge decides", "Waiting", ""]}>
            {queue.map((review) => <QueueRow key={review.review_id} review={review} />)}
          </Table>
        )}
      </Card>
      {decided.data && decided.data.items.length > 0 && (
        <Card flush title="Decided by judges" description="These results are locked.">
          <Table head={["Project", "Hackathon", "Submitted", "Status"]}>
            {decided.data.items.map((submission) => (
              <tr key={submission.id}>
                <td className="min-w-48"><Link className={linkStyle} href={`/submissions/${submission.id}`}>{submission.project_title}</Link></td>
                <td className="text-soft">{submission.hackathon_title}</td>
                <td className="whitespace-nowrap text-soft">{dateTime(submission.submitted_at)}</td>
                <td><Badge status={submission.status} /></td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      <Alert>{decided.error}</Alert>
    </>
  );
}

/** One case in the queue, with the totals that the verification engine compared. */
function QueueRow({ review }: { review: PendingReview }) {
  const { data: verification } = useApi<Verification>(
    review.reasons.length ? `/submissions/${review.submission_id}/verification` : null,
  );
  return (
    <tr>
      <td className="min-w-52">
        <Link className={linkStyle} href={`/reviews/${review.review_id}`}>{review.project_title}</Link>
        <p className="text-xs text-muted">{review.hackathon_title}</p>
      </td>
      <td className="tabular-nums">{score(verification?.total_a)}</td>
      <td className="tabular-nums">{score(verification?.total_b)}</td>
      <td>{verification ? <DifferenceCell row={verification} /> : <span className="text-muted">–</span>}</td>
      <td className="min-w-56 text-soft">{review.reasons.map(reasonText).join(". ") || "Sent by the organizer"}</td>
      <td className="whitespace-nowrap text-soft">{timeAgo(review.created_at)}</td>
      <td className="text-right">
        <ButtonLink look="primary" size="sm" href={`/reviews/${review.review_id}`}>Decide</ButtonLink>
      </td>
    </tr>
  );
}
