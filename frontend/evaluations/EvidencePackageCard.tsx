"use client";

import { Download, Fingerprint } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, Card, Skeleton, Table } from "@/components/ui";
import { count } from "@/dashboard/stages";
import { api, ApiError } from "@/lib/api";
import { categoryText, fileNote, fileUse, USE_TEXT, type FileUse } from "@/lib/evidence";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { EvidencePackage } from "@/types/api";

const SHOWN = 10;
const USE_STATUS: Record<FileUse, string> = { used: "valid", partly: "pending", left_out: "pending", not_read: "calm" };

/** The text that both evaluators received, and what happened to every file of the project. */
export function EvidencePackageCard({ submissionId }: { submissionId: string }) {
  const { data, error, failure } = useApi<EvidencePackage>(`/submissions/${submissionId}/evidence-package`);
  const { busy, error: downloadError, run } = useAction();
  const [all, setAll] = useState(false);
  if (failure instanceof ApiError && failure.status === 404) return null; // evaluated before version 2.0, or not at all
  if (!data) return error ? <Alert>{error}</Alert> : <Skeleton className="h-40" />;

  const { summary, files } = data;
  const code = submissionId.replaceAll("-", "").slice(0, 10);
  const downloads = [["submission.md", `submission_${code}.md`], ["processing_manifest.json", `processing_manifest_${code}.json`]];
  const numbers = [
    ["Files handed in or linked", summary.files.toLocaleString("en")],
    ["Read by our program", summary.files_read.toLocaleString("en")],
    ["Given to both evaluators", summary.files_used.toLocaleString("en")],
    ["Length in tokens", `about ${(Math.max(1, Math.round(summary.estimated_tokens / 100)) * 100).toLocaleString("en")}`],
  ];
  return (
    <Card flush title="What both evaluators received"
      description="One text, submission.md, the same for A and B. Secrets and names were removed before."
      actions={!data.purged && (
        <div className="flex flex-wrap gap-2">
          {downloads.map(([file, savedAs]) => (
            <Button key={file} look="secondary" size="sm" busy={busy} onClick={() => run(() => api.download(`/submissions/${submissionId}/${file}`, savedAs))}>
              {!busy && <Download aria-hidden className="size-4" />} {file}
            </Button>
          ))}
        </div>
      )}>
      <div className="space-y-4 px-5 pb-5">
        <Alert>{downloadError}</Alert>
        {data.purged && <Alert look="info">The text was deleted after the retention time. Its fingerprint and these numbers stay.</Alert>}
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 lg:grid-cols-4">
          {numbers.map(([name, value]) => (
            <div key={name}>
              <dt className="text-xs text-muted">{name}</dt>
              <dd className="mt-0.5 text-lg font-semibold tabular-nums tracking-tight">{value}</dd>
            </div>
          ))}
        </dl>
        {summary.limitations.length > 0 && (
          <ul className="list-disc space-y-1 pl-4 text-[0.8125rem] text-soft marker:text-line-strong">
            {summary.limitations.map((sentence) => <li key={sentence}>{sentence}</li>)}
          </ul>
        )}
        <p className="flex items-start gap-2 text-xs text-muted">
          <Fingerprint aria-hidden className="mt-px size-3.5 shrink-0" />
          <span>Frozen on {dateTime(data.created_at)}. SHA-256 <span className="break-all font-mono">{data.sha256}</span></span>
        </p>
      </div>
      {files.length > 0 && (
        <>
          <Table head={["File", "Kind", "Evaluators", "Places or reason"]}>
            {(all ? files : files.slice(0, SHOWN)).map((file) => {
              const use = fileUse(file);
              return (
                <tr key={file.id}>
                  <td className="min-w-52 max-w-80 break-all font-mono text-xs">{file.path}</td>
                  <td className="whitespace-nowrap text-soft">{categoryText(file.category)}</td>
                  <td><Badge status={USE_STATUS[use]} text={USE_TEXT[use]} /></td>
                  <td className="min-w-40 text-[0.8125rem] text-muted">{fileNote(file)}</td>
                </tr>
              );
            })}
          </Table>
          {files.length > SHOWN && (
            <div className="border-t border-line px-5 py-3">
              <Button look="ghost" size="sm" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${count(files.length, "line")}`}</Button>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
