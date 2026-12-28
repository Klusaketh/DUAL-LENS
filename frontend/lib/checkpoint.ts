// The checkpoint of the audit log: number and hash of the newest entry as one text, "124-9f3c…".

export function checkpointOf(report: { records_checked: number; last_hash: string | null }): string | null {
  return report.last_hash ? `${report.records_checked}-${report.last_hash}` : null;
}

/** The query for the server. An empty text means: check without a checkpoint. */
export function parseCheckpoint(text: string): string {
  const value = text.trim().toLowerCase();
  if (!value) return "";
  const parts = value.match(/^(\d{1,15})-([0-9a-f]{64})$/);
  if (!parts) throw new Error("This is not a complete checkpoint. It looks like 124-9f3c… with 64 characters after the line.");
  return `?checkpoint_no=${Number(parts[1])}&checkpoint_hash=${parts[2]}`;
}
