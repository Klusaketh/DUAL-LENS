"use client";

import { FolderGit2, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, Field, inputStyle } from "@/components/ui";
import { count } from "@/dashboard/stages";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { StarterProject } from "@/types/api";

/** The code that all teams started from. It is no copy, so it does not count. */
export function StarterProjectCard({ hackathonId, canChange, onChange }: {
  hackathonId: string;
  canChange: boolean;
  onChange: () => Promise<void>;
}) {
  const path = `/reports/hackathons/${hackathonId}/starter-project`;
  const { data: starter, reload } = useApi<StarterProject | null>(path);
  const { busy, error, run } = useAction();
  const [url, setUrl] = useState("");
  if (!canChange && !starter) return null;

  const change = (action: () => Promise<unknown>) => run(async () => {
    await action();
    setUrl("");
    await Promise.all([reload(), onChange()]);
  });

  function save(event: FormEvent) {
    event.preventDefault();
    void change(() => api.put(path, { url }));
  }

  return (
    <Card title="Starter project" description="Did all teams start from the same code? Then it does not count as similar.">
      <div className="space-y-4">
        <Alert>{error}</Alert>
        {starter && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line px-3.5 py-2.5 text-sm">
            <span className="flex min-w-0 items-center gap-2.5">
              <FolderGit2 aria-hidden className="size-4 shrink-0 text-muted" />
              <span className="min-w-0">
                <span className="block break-all font-medium">{starter.url.replace("https://", "")}</span>
                <span className="text-xs text-muted">{count(starter.files, "file")} read on {dateTime(starter.created_at)}</span>
              </span>
            </span>
            {canChange && (
              <Button look="danger" size="sm" disabled={busy} onClick={() => change(() => api.delete(path))}>
                <Trash2 aria-hidden className="size-4" /> Remove
              </Button>
            )}
          </div>
        )}
        {canChange && !starter && (
          <form method="post" onSubmit={save} className="space-y-3">
            <Field label="Public GitHub link" hint="The server reads it once and compares all projects again.">
              <input className={inputStyle} type="url" required maxLength={500} placeholder="https://github.com/name/starter"
                value={url} onChange={(event) => setUrl(event.target.value)} />
            </Field>
            <Button type="submit" look="secondary" busy={busy}>Read this project</Button>
          </form>
        )}
      </div>
    </Card>
  );
}
