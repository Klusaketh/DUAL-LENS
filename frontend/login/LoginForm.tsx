"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { PasswordField } from "@/components/PasswordField";
import { Alert, Button, Field, inputStyle } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/hooks";

const EMAIL_KEY = "dual-lens-email"; // only the address, never the password

export function LoginForm() {
  const { login } = useAuth();
  const { busy, error, run } = useAction();
  const emailInput = useRef<HTMLInputElement>(null);
  const [remember, setRemember] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem(EMAIL_KEY);
    if (!saved) return;
    if (emailInput.current && !emailInput.current.value) emailInput.current.value = saved;
    setRemember(true);
  }, []);

  /** Reads the form itself, so text that was typed while the page was loading counts too. */
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    void run(async () => {
      await login(email, password);
      if (remember) localStorage.setItem(EMAIL_KEY, email);
      else localStorage.removeItem(EMAIL_KEY);
    });
  }

  return (
    <>
      <h1 className="text-[1.75rem] font-semibold tracking-[-0.03em]">Log in</h1>
      <form method="post" onSubmit={submit} className="mt-7 space-y-4" aria-busy={busy}>
        <Field label="Email">
          <input ref={emailInput} name="email" type="email" autoComplete="username" required autoFocus
            aria-invalid={error !== null} className={`${inputStyle} h-10`} />
        </Field>
        <PasswordField label="Password" autoComplete="current-password" invalid={error !== null} />
        <label className="flex w-fit items-center gap-2.5 text-sm text-soft">
          <input type="checkbox" className="check" checked={remember} onChange={(event) => setRemember(event.target.checked)} />
          Remember my email on this device
        </label>
        <Alert>{error}</Alert>
        <Button type="submit" busy={busy} className="h-11 w-full">{busy ? "Logging in…" : "Log in"}</Button>
      </form>
    </>
  );
}
