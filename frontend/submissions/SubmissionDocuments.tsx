"use client";

import { ExternalLink, FileText, FolderGit2, MonitorPlay, Trash2 } from "lucide-react";
import { Alert, Badge, Button, Empty, linkStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, FILE_CATEGORIES, fileSize } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { FileCategory, Submission } from "@/types/api";

/** The uploaded files. `onRemove` and `onCategory` are given only while the team may change them. */
export function SubmissionDocuments({ submission, onRemove, onCategory }: {
  submission: Submission;
  onRemove?: (fileId: string) => void;
  onCategory?: (fileId: string, category: FileCategory) => void;
}) {
  const { busy, error, run } = useAction();
  return (
    <div className="space-y-3">
      <Alert>{error}</Alert>
      {submission.files.length === 0 && !onRemove && <Empty icon={FileText}>No documents.</Empty>}
      <ul className="space-y-2">
        {submission.files.map((file) => (
          <li key={file.id} className="flex animate-enter flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-subtle"><FileText aria-hidden className="size-4 text-muted" /></span>
            <div className="min-w-0 flex-1 basis-40">
              <button
                type="button"
                disabled={busy || file.purged_at !== null}
                className={`break-all text-left ${linkStyle}`}
                onClick={() =>
                  run(() => api.download(`/submissions/${submission.id}/files/${file.id}/download`, file.original_filename))
                }
              >
                {file.original_filename}
              </button>
              <p className="mt-0.5 text-xs text-muted">
                {!onCategory && `${FILE_CATEGORIES[file.category]}, `}
                {fileSize(file.size_bytes)}
                {file.page_count && `, ${file.page_count} pages`}
                {file.extraction_error && `. ${file.extraction_error}`}
                {file.purged_at && `. Deleted on ${dateTime(file.purged_at)}, after the retention time`}
              </p>
            </div>
            {onCategory && (
              <select aria-label={`Category of ${file.original_filename}`} value={file.category}
                className="rounded-md border border-line bg-surface px-2 py-1 text-xs"
                onChange={(event) => onCategory(file.id, event.target.value as FileCategory)}>
                {Object.entries(FILE_CATEGORIES).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
              </select>
            )}
            <Badge status={file.extraction_status} text={file.extraction_status === "extracted" ? "Text found" : undefined} />
            {onRemove && (
              <Button look="danger" size="sm" className="px-2" aria-label={`Remove ${file.original_filename}`} onClick={() => onRemove(file.id)}>
                <Trash2 aria-hidden className="size-4" />
              </Button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ProjectText({ submission }: { submission: Submission }) {
  const links = [
    { name: "GitHub", url: submission.github_url, icon: FolderGit2 },
    { name: "Demo", url: submission.demo_url, icon: MonitorPlay },
  ];
  return (
    <div className="space-y-4 text-sm">
      <p className="max-w-3xl whitespace-pre-wrap break-words leading-relaxed text-soft">{submission.project_description}</p>
      {([
        ["Problem", submission.problem_statement],
        ["Proposed solution", submission.proposed_solution],
        ["Tech stack", submission.tech_stack],
      ] as const).map(([name, text]) => text && (
        <div key={name} className="max-w-3xl">
          <h4 className="font-medium">{name}</h4>
          <p className="mt-1 whitespace-pre-wrap break-words leading-relaxed text-soft">{text}</p>
        </div>
      ))}
      {submission.additional_info && (
        <p className="max-w-3xl whitespace-pre-wrap break-words text-muted">{submission.additional_info}</p>
      )}
      {links.some((link) => link.url) && (
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {links.map(({ name, url, icon: Icon }) => url && (
            <li key={name} className="min-w-0">
              <a className="inline-flex min-h-9 items-center gap-2 text-soft transition-colors hover:text-ink" href={url} target="_blank" rel="noopener noreferrer">
                <Icon aria-hidden className="size-4 shrink-0 text-muted" />
                <span className={`break-all ${linkStyle}`}>{name}: {url.replace("https://", "")}</span>
                <ExternalLink aria-hidden className="size-3.5 shrink-0 text-muted" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
