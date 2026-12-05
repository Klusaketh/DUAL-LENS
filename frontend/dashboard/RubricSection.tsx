"use client";

import { ChevronDown, ListChecks, Lock, Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "@/components/Dialog";
import { ErrorState } from "@/components/ErrorState";
import { Alert, Badge, Button, Card, Empty, Loading } from "@/components/ui";
import { RubricEditor } from "@/dashboard/RubricEditor";
import { RubricTable } from "@/dashboard/RubricTable";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Hackathon, Rubric } from "@/types/api";

/** All rubric versions: edit a draft, approve it, or start a new version. */
export function RubricSection({ hackathon, onChange }: { hackathon: Hackathon; onChange: () => Promise<void> }) {
  const { data: rubrics, failure, reload } = useApi<Rubric[]>(`/hackathons/${hackathon.id}/rubrics`);
  const { busy, error: actionError, run } = useAction();
  const [editing, setEditing] = useState<"new" | Rubric | null>(null);
  const [approving, setApproving] = useState<Rubric | null>(null);
  const changeable = ["draft", "open", "closed"].includes(hackathon.status);
  if (!rubrics) return failure ? <ErrorState failure={failure} onRetry={reload} /> : <Loading lines={4} />;

  const hasDraft = rubrics.some((rubric) => rubric.status === "draft");
  const refresh = async () => {
    setEditing(null);
    await Promise.all([reload(), onChange()]);
  };
  const approve = (rubric: Rubric) =>
    run(async () => {
      await api.post(`/rubrics/${rubric.id}/approve`);
      setApproving(null);
      await refresh();
    });

  if (editing) {
    return (
      <Card title={editing === "new" ? "New rubric version" : `Edit version ${editing.version}`}
        description="Both AI evaluators score with exactly this text. The maximum marks must add up to 100.">
        <RubricEditor
          hackathonId={hackathon.id}
          draft={editing === "new" ? null : editing}
          startFrom={editing === "new" ? rubrics[0] : editing}
          onSaved={refresh}
          onCancel={() => setEditing(null)}
        />
      </Card>
    );
  }

  return (
    <>
      {rubrics.length === 0 && (
        <Card>
          <Empty icon={ListChecks} title="No rubric yet"
            action={changeable && <Button onClick={() => setEditing("new")}><Plus aria-hidden className="size-4" /> Create rubric</Button>}>
            Evaluation needs an approved rubric. Both evaluators use the same one.
          </Empty>
        </Card>
      )}
      {changeable && !hasDraft && rubrics.length > 0 && (
        <div className="flex justify-end">
          <Button look="secondary" onClick={() => setEditing("new")}><Plus aria-hidden className="size-4" /> New version</Button>
        </div>
      )}
      {rubrics.map((rubric) => (
        <details key={rubric.id} open={rubric.status !== "archived"} className="group rounded-xl border border-line bg-surface shadow-card">
          <summary className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl px-5 py-4 transition-colors hover:bg-canvas">
            <h2 className="text-[0.9375rem] font-semibold">Version {rubric.version}: {rubric.title}</h2>
            <Badge status={rubric.status} />
            {rubric.approved_at && (
              <span className="flex items-center gap-1.5 text-[0.8125rem] text-muted">
                <Lock aria-hidden className="size-3.5" /> Approved {dateTime(rubric.approved_at)}
              </span>
            )}
            <ChevronDown aria-hidden className="ml-auto size-4 text-muted transition-transform group-open:rotate-180" />
          </summary>
          <RubricTable rubric={rubric} guidance />
          {rubric.status === "draft" && changeable && (
            <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-4">
              <Button onClick={() => setApproving(rubric)}><Lock aria-hidden className="size-4" /> Approve</Button>
              <Button look="secondary" onClick={() => setEditing(rubric)}><Pencil aria-hidden className="size-4" /> Edit</Button>
            </div>
          )}
        </details>
      ))}
      <ConfirmDialog
        open={approving !== null} title="Approve this rubric?" action="Approve rubric" busy={busy} error={actionError}
        onClose={() => setApproving(null)} onConfirm={() => approving && approve(approving)}
      >
        <p>An approved rubric can never be changed, only replaced by a new version. Both evaluators will use it.</p>
      </ConfirmDialog>
    </>
  );
}
