"use client";

import { RefreshCw, ScrollText } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Alert, Badge, Button, Card, Empty, Loading, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, label } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { AuditEntry, Page } from "@/types/api";

/** Newest entries first, loaded page by page. */
export function AuditTable({ hackathonId }: { hackathonId?: string }) {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const { busy, error, run } = useAction();

  const load = useCallback(
    (from: string | null) =>
      run(async () => {
        const query = new URLSearchParams({ limit: "25" });
        if (hackathonId) query.set("hackathon_id", hackathonId);
        if (from) query.set("cursor", from);
        const page = await api.get<Page<AuditEntry>>(`/audit-logs?${query}`);
        setEntries((current) => (from ? [...current, ...page.items] : page.items));
        setCursor(page.next_cursor);
      }),
    [hackathonId, run],
  );

  useEffect(() => {
    void load(null);
  }, [load]);

  return (
    <Card
      flush
      title={hackathonId ? "Audit log of this hackathon" : "Entries"}
      description="Newest first. Entries can be added, never changed."
      actions={
        <Button look="secondary" size="sm" disabled={busy} onClick={() => load(null)}>
          <RefreshCw aria-hidden className={`size-3.5 ${busy ? "animate-spin" : ""}`} /> Refresh
        </Button>
      }
    >
      <div className="px-5"><Alert>{error}</Alert></div>
      {entries.length === 0 && !error && (busy ? <div className="px-5 pb-5"><Loading /></div> : <Empty icon={ScrollText}>No entries.</Empty>)}
      {entries.length > 0 && (
        <Table head={["No.", "Time", "Who", "Action", "Details", "Hash"]}>
          {entries.map((entry) => (
            <tr key={entry.sequence_no} className="align-top">
              <td className="tabular-nums text-muted">{entry.sequence_no}</td>
              <td className="whitespace-nowrap text-soft">{dateTime(entry.created_at)}</td>
              <td className="whitespace-nowrap text-soft">{entry.actor_name ?? "System"}</td>
              <td className="whitespace-nowrap font-medium">
                {label(entry.action)}
                {entry.outcome && entry.outcome !== "success" && <span className="ml-2"><Badge status="failed" text={label(entry.outcome)} /></span>}
              </td>
              <td className="min-w-72 break-all text-xs text-muted">
                {Object.entries(entry.details)
                  .map(([name, value]) => `${name}: ${typeof value === "string" ? value : JSON.stringify(value)}`)
                  .join(", ")}
                {entry.request_id && <span className="mt-0.5 block font-mono text-[0.6875rem]">Request {entry.request_id}</span>}
              </td>
              <td className="font-mono text-xs text-muted" title={entry.record_hash}>{entry.record_hash.slice(0, 10)}…</td>
            </tr>
          ))}
        </Table>
      )}
      {cursor && (
        <div className="border-t border-line px-5 py-3">
          <Button look="secondary" size="sm" disabled={busy} onClick={() => load(cursor)}>Load older entries</Button>
        </div>
      )}
    </Card>
  );
}
