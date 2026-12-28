"use client";

import { RotateCcw, Send } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Field, inputStyle, Loading, PageHeader } from "@/components/ui";
import { RubricTable } from "@/dashboard/RubricTable";
import { api } from "@/lib/api";
import { RequireRole } from "@/lib/auth";
import { dateTime, deadlines, FILE_CATEGORIES } from "@/lib/format";
import { useZipUploads } from "@/lib/health";
import { useAction, useApi } from "@/lib/hooks";
import { DropZone, problemWith, type UploadState } from "@/submissions/DropZone";
import { ProgressSteps } from "@/submissions/ProgressSteps";
import { StudentResult } from "@/submissions/StudentResult";
import { ProjectText, SubmissionDocuments } from "@/submissions/SubmissionDocuments";
import { SubmissionForm } from "@/submissions/SubmissionForm";
import { TeamHistory } from "@/submissions/TeamHistory";
import { TeamSection } from "@/submissions/TeamSection";
import type { FileCategory, Hackathon, Page, PrivacyNotice, Rubric, Submission, Team } from "@/types/api";

export default function StudentHackathonPage() {
  return (
    <RequireRole roles={["student"]}>
      <Project />
    </RequireRole>
  );
}

function Project() {
  const { hackathonId } = useParams<{ hackathonId: string }>();
  const hackathon = useApi<Hackathon>(`/hackathons/${hackathonId}`);
  const teams = useApi<Team[]>(`/hackathons/${hackathonId}/teams`);
  const rubrics = useApi<Rubric[]>(`/hackathons/${hackathonId}/rubrics`);
  const submissions = useApi<Page<Submission>>(`/submissions?hackathon_id=${hackathonId}`, (page) =>
    page.items.some((item) => item.status !== "draft" && !item.results_released),
  );
  const failure = hackathon.failure ?? teams.failure ?? submissions.failure;
  if (!hackathon.data || !teams.data || !submissions.data) {
    const retry = () => Promise.all([hackathon.reload(), teams.reload(), submissions.reload()]).then(() => undefined);
    return failure
      ? <ErrorState failure={failure} onRetry={retry} back={{ href: "/student", text: "My hackathons" }} />
      : <Loading lines={5} />;
  }

  const team = teams.data[0];
  const submission = submissions.data.items[0];
  const rubric = rubrics.data?.[0];
  const open = hackathon.data.submissions_open;

  return (
    <>
      <PageHeader
        breadcrumbs={[{ href: "/student", text: "My hackathons" }]}
        title={hackathon.data.title}
        description={deadlines(hackathon.data)}
        actions={<Badge status={hackathon.data.status} />}
      />
      <Card><ProgressSteps team={team} submission={submission} /></Card>
      {submission?.results_released && <StudentResult submissionId={submission.id} />}
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_21rem]">
        <div className="min-w-0 space-y-6">
          {!team && <TeamSection hackathon={hackathon.data} team={team} onChange={teams.reload} />}
          {team && !submission && open && (
            <Card title="Your project" description="Save a draft first. You can change it until you submit.">
              <SubmissionForm hackathonId={hackathonId} submission={undefined} onChange={submissions.reload} />
            </Card>
          )}
          {team && !submission && !open && <Alert look="info">Submissions are closed for this hackathon.</Alert>}
          {submission && <SubmissionSection submission={submission} open={open} onChange={submissions.reload} />}
          {rubric && (
            <Card flush title="How projects are scored" description="Both AI evaluators and every judge use exactly these criteria.">
              <RubricTable rubric={rubric} />
            </Card>
          )}
        </div>
        <div className="space-y-6">
          {team && <TeamSection hackathon={hackathon.data} team={team} onChange={teams.reload} />}
          {submission && <TeamHistory submissionId={submission.id} version={`${submission.status}-${submission.files.length}-${team?.members.length}`} />}
          <Card title="Problem statement">
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-soft">{hackathon.data.problem_statement}</p>
          </Card>
        </div>
      </div>
    </>
  );
}

function SubmissionSection({ submission, open, onChange }: {
  submission: Submission;
  open: boolean;
  onChange: () => Promise<void>;
}) {
  const { busy, error, run } = useAction();
  const archives = useZipUploads();
  const [upload, setUpload] = useState<UploadState | null>(null);
  const [category, setCategory] = useState<FileCategory>("presentation");
  const path = `/submissions/${submission.id}`;
  const editable = open && submission.status === "draft";
  const perform = (action: () => Promise<unknown>) =>
    run(async () => {
      await action();
      await onChange();
    });

  /** One file after the other. The first problem stops the rest, so it cannot be missed. */
  async function uploadAll(files: File[]) {
    await run(async () => {
      try {
        for (const file of files) {
          const problem = problemWith(file, archives);
          if (problem) throw new Error(problem);
          setUpload({ name: file.name, percent: 0 });
          await api.upload(`${path}/files`, file, (percent) => setUpload({ name: file.name, percent }), { category });
        }
      } finally {
        setUpload(null);
        await onChange();
      }
    });
  }

  return (
    <Card title={editable ? "Your project (draft)" : submission.project_title} actions={<Badge status={submission.status} />}>
      {editable ? (
        <SubmissionForm hackathonId={submission.hackathon_id} submission={submission} onChange={onChange} />
      ) : (
        <ProjectText submission={submission} />
      )}
      <h3 className="mt-8 border-t border-line pt-6 text-[0.9375rem] font-semibold">Documents</h3>
      <p className="mb-4 mt-0.5 text-[0.8125rem] text-muted">The text in these files is what gets evaluated.</p>
      <div className="space-y-3">
        {editable && (
          <Field label="What are you uploading?" hint="You can change it later for each file.">
            <select className={inputStyle} value={category} onChange={(event) => setCategory(event.target.value as FileCategory)}>
              {Object.entries(FILE_CATEGORIES).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
            </select>
          </Field>
        )}
        {editable && <DropZone upload={upload} disabled={busy} onFiles={(files) => files.length && void uploadAll(files)} />}
        <SubmissionDocuments
          submission={submission}
          onRemove={editable ? (fileId) => void perform(() => api.delete(`${path}/files/${fileId}`)) : undefined}
          onCategory={editable ? (fileId, value) => void perform(() => api.patch(`${path}/files/${fileId}`, { category: value })) : undefined}
        />
        <Alert>{error}</Alert>
      </div>
      <div className="mt-6 space-y-4">
        {editable && (
          <HandIn ready={submission.files.some((file) => file.extraction_status === "extracted")} busy={busy} waiting={busy && !upload}
            onSubmit={(version) => perform(() => api.post(`${path}/submit`, { accept_privacy_notice: true, notice_version: version }))} />
        )}
        {submission.status === "awaiting_evaluations" && (
          <Alert look="success">
            Handed in on {dateTime(submission.submitted_at)}.{" "}
            {open && "You can still reopen it until the deadline. Remember to hand it in again."}
          </Alert>
        )}
        {submission.status === "awaiting_evaluations" && open && (
          <Button look="secondary" busy={busy} onClick={() => perform(() => api.post(`${path}/reopen`))}>
            <RotateCcw aria-hidden className="size-4" /> Reopen for changes
          </Button>
        )}
        {submission.status === "draft" && !open && (
          <Alert look="warning">The deadline has passed and this project was not handed in.</Alert>
        )}
      </div>
    </Card>
  );
}

/** The last step of the team: agree to the privacy notice and hand in. */
function HandIn({ ready, busy, waiting, onSubmit }: {
  ready: boolean;
  busy: boolean;
  waiting: boolean;
  onSubmit: (noticeVersion: string) => void;
}) {
  const { data: notice, error } = useApi<PrivacyNotice>("/privacy");
  const [agreed, setAgreed] = useState(false);
  return (
    <div className="rounded-lg bg-canvas p-4">
      <label className="flex items-start gap-3 text-sm text-soft">
        <input type="checkbox" className="check mt-0.5" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
        <span>
          Everyone in our team has read the{" "}
          <Link href="/privacy" target="_blank" className="font-medium text-ink underline underline-offset-4">privacy notice</Link>{" "}
          and agrees that OpenAI and Anthropic process our documents to score them.
        </span>
      </label>
      <Alert>{error}</Alert>
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        <Button busy={waiting} disabled={busy || !ready || !agreed || !notice} onClick={() => notice && onSubmit(notice.version)}>
          {!waiting && <Send aria-hidden className="size-4" />} Hand in project
        </Button>
        {!ready && <p className="text-sm text-muted">Upload at least one document with readable text first.</p>}
      </div>
    </div>
  );
}
