"use client";

import { ChevronLeft, ChevronRight, Download, SearchCheck, SearchX } from "lucide-react";
import { Dialog } from "@/components/Dialog";
import { Alert, Button, SlotMark } from "@/components/ui";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { Evidence, Submission } from "@/types/api";

export interface EvidenceEntry {
  slot: "A" | "B";
  criterion: string;
  evidence: Evidence;
}

function placeOf(evidence: Evidence): string {
  return evidence.matched_location ?? (evidence.location_number ? `location ${evidence.location_number}` : "no location");
}

/** One quote in the comparison. A click opens the details. */
export function EvidenceButton({ evidence, onOpen }: { evidence: Evidence; onOpen: () => void }) {
  const Icon = evidence.is_verified ? SearchCheck : SearchX;
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`block w-full rounded-lg border bg-surface p-3 text-left text-sm shadow-card transition-colors hover:border-line-strong ${evidence.is_verified ? "border-line" : "border-danger/30 bg-danger-bg/40"}`}
    >
      <q className="line-clamp-2 break-words text-ink">{evidence.excerpt}</q>
      <span className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
        <Icon aria-hidden className={`size-3.5 ${evidence.is_verified ? "text-success" : "text-danger"}`} />
        <span className={`font-medium ${evidence.is_verified ? "text-success-ink" : "text-danger-ink"}`}>
          {evidence.is_verified ? "Found in the document" : "Not found in the documents"}
        </span>
        <span className="break-all">{evidence.claimed_source_file}, {placeOf(evidence)}</span>
      </span>
    </button>
  );
}

/** All quotes of both evaluators, one at a time, with the result of our own check. */
export function EvidenceViewer({ entries, index, submission, onChange }: {
  entries: EvidenceEntry[];
  index: number | null;
  submission: Submission;
  onChange: (index: number | null) => void;
}) {
  const { busy, error, run } = useAction();
  const entry = index === null ? undefined : entries[index];
  const file = submission.files.find((item) => item.original_filename === entry?.evidence.claimed_source_file);

  return (
    <Dialog open={entry !== undefined} title="Evidence" wide onClose={() => onChange(null)}>
      {entry && index !== null && (
        <div className="space-y-5 text-sm">
          <p className="flex items-center gap-2.5 text-soft">
            <SlotMark slot={entry.slot} /> Evaluator {entry.slot} for <strong className="font-medium text-ink">{entry.criterion}</strong>
          </p>
          <blockquote className="break-words rounded-lg border border-line bg-canvas p-4 text-[0.9375rem] leading-relaxed">
            <q>{entry.evidence.excerpt}</q>
          </blockquote>
          <Alert look={entry.evidence.is_verified ? "success" : "error"}>
            {entry.evidence.is_verified
              ? "This quote exists in the text that the server extracted from the document."
              : "This quote does not exist in the extracted text. An answer with such a quote is never used automatically."}
          </Alert>
          <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-3">
            <Detail name="Document" value={entry.evidence.claimed_source_file} />
            <Detail name="Found at" value={entry.evidence.matched_location ?? "nowhere"}
              note={entry.evidence.location_mismatch ? `The model named location ${entry.evidence.location_number}.` : undefined} />
            <Detail name="Match with the text"
              value={entry.evidence.match_ratio ? `${Math.floor(Number(entry.evidence.match_ratio))}%` : "not measured"} />
          </dl>
          <Alert>{error}</Alert>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <div className="flex items-center gap-1">
              <Button look="ghost" className="px-2.5" aria-label="Previous quote" disabled={index === 0} onClick={() => onChange(index - 1)}>
                <ChevronLeft aria-hidden className="size-4" />
              </Button>
              <span className="tabular-nums text-muted">{index + 1} of {entries.length}</span>
              <Button look="ghost" className="px-2.5" aria-label="Next quote" disabled={index === entries.length - 1} onClick={() => onChange(index + 1)}>
                <ChevronRight aria-hidden className="size-4" />
              </Button>
            </div>
            {file && (
              <Button look="secondary" busy={busy}
                onClick={() => run(() => api.download(`/submissions/${submission.id}/files/${file.id}/download`, file.original_filename))}>
                {!busy && <Download aria-hidden className="size-4" />} Open the document
              </Button>
            )}
          </div>
        </div>
      )}
    </Dialog>
  );
}

function Detail({ name, value, note }: { name: string; value: string; note?: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted">{name}</dt>
      <dd className="mt-0.5 break-all font-medium">{value}</dd>
      {note && <dd className="mt-0.5 text-xs text-warning-ink">{note}</dd>}
    </div>
  );
}
