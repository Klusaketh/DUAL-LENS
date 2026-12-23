"use client";

import { History } from "lucide-react";
import { Card, Empty, Loading } from "@/components/ui";
import { dateTime, historyText } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import type { HistoryEntry } from "@/types/api";

/** What the team did with its project, newest first. Evaluation steps are not shown here. */
export function TeamHistory({ submissionId, version }: { submissionId: string; version: string }) {
  // `version` changes whenever the submission changes, so the list reloads with it.
  const { data } = useApi<HistoryEntry[]>(`/submissions/${submissionId}/history?v=${encodeURIComponent(version)}`);
  return (
    <Card title="Team history" description="Every change your team made, newest first.">
      {!data && <Loading lines={3} />}
      {data?.length === 0 && <Empty icon={History}>Nothing yet.</Empty>}
      {data && data.length > 0 && (
        <ol className="space-y-3 text-sm">
          {data.map((entry, index) => (
            <li key={`${entry.at}-${index}`} className="border-l-2 border-line pl-3">
              <p className="font-medium">{historyText(entry.action)}{entry.detail && <span className="font-normal text-soft">: {entry.detail}</span>}</p>
              <p className="text-xs text-muted">{dateTime(entry.at)}{entry.actor_name && `, ${entry.actor_name}`}</p>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
