"use client";

import { Fingerprint } from "lucide-react";
import { useState } from "react";
import { Alert, Button, Card, PageHeader } from "@/components/ui";
import { AuditTable } from "@/dashboard/AuditTable";
import { api } from "@/lib/api";
import { RequireRole } from "@/lib/auth";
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
  const { busy, error, run } = useAction();
  return (
    <Card
      title="Is the audit log unchanged?"
      description="Every entry contains the hash of the entry before it. The check calculates all hashes again."
      actions={
        <Button busy={busy} onClick={() => run(async () => setReport(await api.get("/audit-logs/verify")))}>
          {!busy && <Fingerprint aria-hidden className="size-4" />} Check the chain
        </Button>
      }
    >
      <Alert>{error}</Alert>
      {report && (
        <Alert look={report.ok ? "success" : "error"}>
          {report.ok
            ? `All ${report.records_checked} entries are intact.`
            : `Entry ${report.first_broken_sequence_no} was changed or is missing.`}
        </Alert>
      )}
    </Card>
  );
}
