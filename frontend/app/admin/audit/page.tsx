"use client";

import { Copy, CopyCheck, Fingerprint } from "lucide-react";
import { useState } from "react";
import { Alert, Button, Card, Field, inputStyle, PageHeader } from "@/components/ui";
import { AuditTable } from "@/dashboard/AuditTable";
import { api } from "@/lib/api";
import { RequireRole } from "@/lib/auth";
import { checkpointOf, parseCheckpoint } from "@/lib/checkpoint";
import { useAction } from "@/lib/hooks";
import type { ChainReport } from "@/types/api";

export default function AuditPage() {
  return (
    <RequireRole roles={["admin"]}>
      <PageHeader title="Audit log" description="Every important step is recorded in a hash chain. Entries can be added, but never changed." />
      <ChainCheck />
      <AuditTable />
    </RequireRole>
  );
}

function ChainCheck() {
  const [report, setReport] = useState<ChainReport | null>(null);
  const [earlier, setEarlier] = useState("");
  const [copied, setCopied] = useState(false);
  const { busy, error, run } = useAction();
  const checkpoint = report && checkpointOf(report);

  const check = () => run(async () => {
    setCopied(false);
    setReport(await api.get(`/audit-logs/verify${parseCheckpoint(earlier)}`));
  });

  return (
    <Card
      title="Is the audit log unchanged?"
      description="Every entry contains the hash of the entry before it. The check calculates all hashes again."
      actions={
        <Button busy={busy} onClick={check}>
          {!busy && <Fingerprint aria-hidden className="size-4" />} Check the chain
        </Button>
      }
    >
      <Field label="Earlier checkpoint (optional)" hint="Only with it, the check also notices when somebody has removed the newest entries.">
        <input className={`${inputStyle} font-mono`} value={earlier} placeholder="124-9f3c…" autoComplete="off" onChange={(event) => setEarlier(event.target.value)} />
      </Field>
      <div className="mt-4 space-y-3">
        <Alert>{error}</Alert>
        {report && (
          <Alert look={report.ok ? "success" : "error"}>
            {report.first_broken_sequence_no !== null ? `Entry ${report.first_broken_sequence_no} was changed or is missing.`
              : report.checkpoint_ok === false ? "The entry of your checkpoint is missing or different. Newer entries were removed or replaced."
              : `All ${report.records_checked} entries are intact${report.checkpoint_ok ? ", and your checkpoint fits" : ""}.`}
          </Alert>
        )}
        {report?.ok && checkpoint && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-canvas px-4 py-3 text-sm">
            <p className="min-w-0 flex-1 basis-72">
              <span className="font-medium">Checkpoint of today</span>
              <span className="mt-0.5 block break-all font-mono text-xs text-muted">{checkpoint}</span>
              <span className="mt-1 block text-[0.8125rem] text-muted">Keep it outside of Dual Lens, for example in your notes, and compare it before results are released.</span>
            </p>
            <Button look="secondary" size="sm" onClick={() => run(async () => {
              await navigator.clipboard.writeText(checkpoint);
              setCopied(true);
            })}>
              {copied ? <CopyCheck aria-hidden className="size-4 text-success" /> : <Copy aria-hidden className="size-4" />} {copied ? "Copied" : "Copy"}
            </Button>
          </div>
        )}
      </div>
    </Card>
  );
}
