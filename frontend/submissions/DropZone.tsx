"use client";

import { CloudUpload } from "lucide-react";
import { useState, type DragEvent } from "react";
import { useZipUploads } from "@/lib/health";

const DOCUMENTS = [".pdf", ".docx", ".pptx"];
const MAX_MB = 15;

const typesWith = (archives: boolean) => (archives ? [...DOCUMENTS, ".zip"] : DOCUMENTS);
const listOf = (archives: boolean) => (archives ? "PDF, DOCX, PPTX or ZIP" : "PDF, DOCX or PPTX");

export interface UploadState {
  name: string;
  percent: number;
}

/** Quick check before the upload. The server checks the real content again. */
export function problemWith(file: File, archives: boolean): string | null {
  if (!typesWith(archives).some((type) => file.name.toLowerCase().endsWith(type))) return `${file.name} is not a ${listOf(archives)} file.`;
  if (file.size > MAX_MB * 1024 * 1024) return `${file.name} is larger than ${MAX_MB} MB.`;
  return null;
}

/** Drop files here, or click to choose them. */
export function DropZone({ upload, disabled, onFiles }: {
  upload: UploadState | null;
  disabled: boolean;
  onFiles: (files: File[]) => void;
}) {
  const [over, setOver] = useState(false);
  const archives = useZipUploads();

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    if (!disabled) onFiles([...event.dataTransfer.files]);
  }

  return (
    <label
      onDragOver={(event) => { event.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`block rounded-xl border border-dashed p-6 text-center transition-colors duration-150 focus-within:border-brand focus-within:ring-3 focus-within:ring-brand/15 sm:p-8 ${over ? "border-brand bg-accent" : "border-line-strong bg-canvas hover:border-muted hover:bg-subtle/60"}`}
    >
      <input
        type="file" accept={typesWith(archives).join(",")} multiple disabled={disabled} className="sr-only"
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])]);
          event.target.value = ""; // the same file can be chosen again
        }}
      />
      {upload ? (
        <span role="status" className="mx-auto block max-w-sm text-left text-sm">
          <span className="flex justify-between gap-4">
            <span className="truncate font-medium">{upload.name}</span>
            <span className="tabular-nums text-muted">{upload.percent < 100 ? `${upload.percent}%` : "Reading the text…"}</span>
          </span>
          <span className="mt-2.5 block h-1.5 overflow-hidden rounded-full bg-subtle">
            <span className={`block h-full rounded-full bg-brand transition-[width] duration-300 ${upload.percent === 100 ? "animate-pulse" : ""}`}
              style={{ width: `${upload.percent}%` }} />
          </span>
        </span>
      ) : (
        <span className="text-sm">
          <span className="mx-auto mb-3 flex size-10 items-center justify-center rounded-full border border-line bg-surface shadow-card">
            <CloudUpload aria-hidden className={`size-5 ${over ? "text-brand" : "text-muted"}`} />
          </span>
          <span className="font-medium"><span className="text-brand">Choose files</span> or drag them here</span>
          <span className="mt-1 block text-[0.8125rem] text-muted">{listOf(archives)}, up to {MAX_MB} MB each, at most 5 files</span>
        </span>
      )}
    </label>
  );
}
