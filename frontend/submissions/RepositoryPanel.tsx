"use client";

import { FileCode2, GitCommitHorizontal, Globe, RefreshCw } from "lucide-react";
import { useCallback, useState } from "react";
import { Dialog } from "@/components/Dialog";
import { Alert, Badge, Button, Card, Loading, linkStyle } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTime, fileSize, statusText } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { RepositoryFile, RepositorySnapshot, Submission } from "@/types/api";

type FileContent = RepositoryFile & { content: string };

/** The team's public repository at one fixed commit, and the demo link check. Code is never run. */
export function RepositoryPanel({ submission }: { submission: Submission }) {
  const { user } = useAuth();
  const path = `/submissions/${submission.id}/repository`;
  // Wrapped, because the API answers null when nothing was read yet.
  const load = useCallback(async () => ({ snapshot: await api.get<RepositorySnapshot | null>(path) }), [path]);
  const { data, reload } = useLoad(load, ({ snapshot }) => !snapshot && submission.status === "awaiting_evaluations" && 3000);
  const snapshot = data?.snapshot ?? null;
  const loading = data === null;
  const { busy, error, run } = useAction();
  const [open, setOpen] = useState<FileContent | null>(null);
  if (!submission.github_url && !submission.demo_url) return null;

  const canRecapture = user?.role === "organizer" && submission.status === "awaiting_evaluations";
  const recapture = () =>
    run(async () => {
      await api.post(`${path}/capture`);
      await new Promise((resolve) => setTimeout(resolve, 1200));
      await reload();
    });
  const show = (file: RepositoryFile) => run(async () => setOpen(await api.get<FileContent>(`${path}/files/${file.id}`)));

  return (
    <Card
      title="Repository and demo"
      description="Read from GitHub at one fixed commit. Nobody ran the code; a reachable demo is not proof that it works."
      actions={canRecapture && (
        <Button look="secondary" size="sm" busy={busy} onClick={recapture}>
          {!busy && <RefreshCw aria-hidden className="size-3.5" />} Read again
        </Button>
      )}
    >
      <Alert>{error}</Alert>
      {loading && !snapshot && <Loading lines={2} />}
      {!loading && !snapshot && <p className="text-sm text-muted">Not read yet. This happens right after the team submits.</p>}
      {snapshot && (
        <div className="space-y-4 text-sm">
          {snapshot.blocks_auto_finalization && (
            <Alert look="warning">
              The code behind this link could not be checked, so this submission is never finalized automatically.
            </Alert>
          )}
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            <div>
              <dt className="text-xs text-muted">Repository</dt>
              <dd className="mt-1 flex flex-wrap items-center gap-2">
                <Badge status={snapshot.status} />
                {snapshot.source_url && (
                  <a href={snapshot.source_url} target="_blank" rel="noopener noreferrer nofollow" className={`${linkStyle} break-all`}>
                    {snapshot.owner && snapshot.name ? `${snapshot.owner}/${snapshot.name}` : snapshot.source_url}
                  </a>
                )}
              </dd>
              {snapshot.detail && <dd className="mt-1 text-xs text-muted">{snapshot.detail}</dd>}
            </div>
            {snapshot.commit_sha && (
              <div>
                <dt className="text-xs text-muted">Frozen at commit</dt>
                <dd className="mt-1 flex items-center gap-1.5 font-mono text-xs">
                  <GitCommitHorizontal aria-hidden className="size-3.5 text-muted" />
                  {snapshot.commit_sha.slice(0, 12)} <span className="font-sans text-muted">on {snapshot.default_branch}</span>
                </dd>
                <dd className="mt-1 text-xs text-muted">Read {dateTime(snapshot.captured_at)}</dd>
              </div>
            )}
            {snapshot.demo_check && (
              <div>
                <dt className="text-xs text-muted">Demo link</dt>
                <dd className="mt-1 flex flex-wrap items-center gap-2">
                  <Badge status={snapshot.demo_check.status} />
                  <span className="flex items-center gap-1 break-all text-soft">
                    <Globe aria-hidden className="size-3.5 shrink-0 text-muted" />{snapshot.demo_check.url}
                  </span>
                </dd>
                <dd className="mt-1 text-xs text-muted">{snapshot.demo_check.detail}</dd>
              </div>
            )}
          </dl>

          {snapshot.files.length > 0 && (
            <div>
              <p className="text-xs text-muted">
                {snapshot.files_read} of {snapshot.files_total} text files read ({fileSize(snapshot.bytes_read)})
                {snapshot.truncated && " · limits reached, some files were left out"}
                {Object.keys(snapshot.languages).length > 0 &&
                  ` · ${Object.entries(snapshot.languages).map(([kind, count]) => `${count} ${kind}`).join(", ")}`}
              </p>
              <ul className="mt-2 divide-y divide-line rounded-lg border border-line">
                {snapshot.files.map((file) => (
                  <li key={file.id}>
                    <button type="button" onClick={() => show(file)}
                      className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left hover:bg-canvas">
                      <span className="flex min-w-0 items-center gap-2 font-mono text-xs">
                        <FileCode2 aria-hidden className="size-3.5 shrink-0 text-muted" />
                        <span className="truncate">{file.path}</span>
                      </span>
                      <span className="shrink-0 text-xs text-muted">{fileSize(file.size_bytes)}</span>
                    </button>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-muted">
                Both evaluators received these files as <code>repo/…</code> text{snapshot.is_demo_fixture && " (built-in demo repository)"}.
                Evidence quotes may point to them.
              </p>
            </div>
          )}
          {snapshot.status !== "captured" && snapshot.status !== "skipped" && (
            <p className="text-xs text-muted">{statusText(snapshot.status)}: a human decides this submission.</p>
          )}
        </div>
      )}

      <Dialog open={open !== null} title={open?.path ?? ""} description="Student code, shown as text. It is never executed."
        onClose={() => setOpen(null)} wide>
        <pre className="max-h-[60vh] overflow-auto rounded-lg bg-canvas p-4 font-mono text-xs leading-relaxed">{open?.content}</pre>
      </Dialog>
    </Card>
  );
}
