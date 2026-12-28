"use client";

import { X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode, type SyntheticEvent } from "react";
import { Alert, Button, inputStyle } from "@/components/ui";

/**
 * Connects React state to the browser's <dialog>. Escape updates the state at once (the browser
 * would report the close a moment later, and a shortcut pressed in between would see an old state).
 * A late close event of an earlier close never closes a dialog that was opened again meanwhile.
 */
export function useModal(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog?.open) dialog?.showModal();
    if (!open && dialog?.open) dialog.close();
  }, [open]);
  return {
    ref,
    onCancel: (event: SyntheticEvent<HTMLDialogElement>) => {
      event.preventDefault(); // React closes the dialog when the state says so
      onClose();
    },
    onClose: () => {
      if (!ref.current?.open) onClose();
    },
  };
}

/** The browser's own <dialog>: it keeps the focus inside and closes with Escape. */
export function Dialog({ open, title, description, onClose, wide = false, children }: {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  wide?: boolean;
  children: ReactNode;
}) {
  const modal = useModal(open, onClose);

  return (
    <dialog
      {...modal}
      aria-label={title}
      onClick={(event) => event.target === event.currentTarget && onClose()} // a click beside the box
      className={`m-auto max-h-[85vh] w-[calc(100%-2rem)] overflow-y-auto rounded-xl border border-line bg-surface p-0 text-ink shadow-popover ${wide ? "max-w-2xl" : "max-w-md"}`}
    >
      {open && (
        <div className="p-6">
          <div className="mb-5 flex items-start justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold">{title}</h2>
              {description && <p className="mt-1 text-sm text-muted">{description}</p>}
            </div>
            <button type="button" aria-label="Close" onClick={onClose}
              className="-mr-2 -mt-1 flex size-8 items-center justify-center rounded-lg text-muted transition-colors hover:bg-subtle hover:text-ink">
              <X aria-hidden className="size-4" />
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}

/** Asks before a step that cannot be undone. Stays open when the server refuses it. */
export function ConfirmDialog({ open, title, action, confirmWord, busy, error, onConfirm, onClose, children }: {
  open: boolean;
  title: string;
  action: string;
  confirmWord?: string;
  busy: boolean;
  error: string | null;
  onConfirm: () => void;
  onClose: () => void;
  children: ReactNode;
}) {
  const [typed, setTyped] = useState("");
  useEffect(() => { if (!open) setTyped(""); }, [open]);
  return (
    <Dialog open={open} title={title} onClose={onClose}>
      <div className="space-y-5 text-sm text-soft">
        {children}
        {confirmWord && <label className="block">Type <strong>{confirmWord}</strong> to confirm
          <input className={inputStyle} autoComplete="off" value={typed} onChange={e => setTyped(e.target.value)} />
        </label>}
        <Alert>{error}</Alert>
        <div className="flex flex-wrap justify-end gap-2">
          <Button look="secondary" onClick={onClose}>Cancel</Button>
          <Button disabled={Boolean(confirmWord && typed.trim() !== confirmWord)} busy={busy} onClick={onConfirm}>{action}</Button>
        </div>
      </div>
    </Dialog>
  );
}
