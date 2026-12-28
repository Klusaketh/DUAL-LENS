"use client";

import { LogIn, WifiOff } from "lucide-react";
import { useEffect, useSyncExternalStore, type FormEvent } from "react";
import { useModal } from "@/components/Dialog";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/hooks";

function subscribeOnline(notify: () => void) {
  window.addEventListener("online", notify);
  window.addEventListener("offline", notify);
  return () => {
    window.removeEventListener("online", notify);
    window.removeEventListener("offline", notify);
  };
}

/** False while the browser has no network. */
export function useOnline(): boolean {
  return useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);
}

const BAR = "flex flex-wrap items-center justify-center gap-x-3 gap-y-1 border-b px-4 py-2 text-center text-xs font-medium sm:text-[0.8125rem]";

/** Tells the user that the network is gone. Pages load their data again when it is back. */
export function ConnectionBanner() {
  if (useOnline()) return null;
  return (
    <p role="status" className={`${BAR} border-danger/25 bg-danger-bg text-danger-ink`}>
      <WifiOff aria-hidden className="size-4 shrink-0 text-danger" />
      You are offline. Nothing can be saved until the connection is back. The page updates by itself then.
    </p>
  );
}

/** While the login has ended: a bar that stays, and a dialog to log in again without leaving the page. */
export function SessionNotice({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { expired, user } = useAuth();
  if (!expired || !user) return null;
  return (
    <>
      <div role="status" className={`${BAR} border-warning/30 bg-warning-bg text-warning-ink`}>
        Your session has ended. What you typed on this page is still here.
        <Button size="sm" look="secondary" className="h-7" onClick={() => onOpenChange(true)}>
          <LogIn aria-hidden className="size-3.5" /> Log in again
        </Button>
      </div>
      <SessionDialog open={open} email={user.email} onClose={() => onOpenChange(false)} />
    </>
  );
}

function SessionDialog({ open, email, onClose }: { open: boolean; email: string; onClose: () => void }) {
  const { resume, logout } = useAuth();
  const { busy, error, run } = useAction();
  const modal = useModal(open, onClose);

  // Runs after useModal opened the dialog. The dialog focuses its first field (the email), which is
  // already filled in, so start at the password.
  useEffect(() => {
    if (open) modal.ref.current?.querySelector<HTMLInputElement>('input[name="password"]')?.focus();
  }, [open, modal.ref]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(() => resume(String(form.get("email")), String(form.get("password"))));
  }

  return (
    <dialog {...modal} aria-labelledby="session-title"
      className="m-auto w-[calc(100%-2rem)] max-w-sm rounded-xl border border-line bg-surface p-0 text-ink shadow-popover">
      {open && (
        <form method="post" onSubmit={submit} className="space-y-4 p-6">
          <div>
            <h2 id="session-title" className="text-base font-semibold">Log in again</h2>
            <p className="mt-1 text-sm text-muted">
              For your security, logins end after some hours. This page stays open, so nothing you typed is lost.
              After logging in, repeat the last step.
            </p>
          </div>
          <Field label="Email">
            <input name="email" type="email" autoComplete="username" required defaultValue={email} className={inputStyle} />
          </Field>
          <Field label="Password">
            <input name="password" type="password" autoComplete="current-password" required className={inputStyle} />
          </Field>
          <Alert>{error}</Alert>
          <div className="flex flex-col gap-2 pt-1">
            <Button type="submit" busy={busy} className="h-10">Log in and continue</Button>
            <Button look="ghost" onClick={logout}>Go to the login page</Button>
          </div>
        </form>
      )}
    </dialog>
  );
}
