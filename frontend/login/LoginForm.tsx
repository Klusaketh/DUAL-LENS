"use client";

import { Eye, EyeOff } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Alert, Button, Field, fieldBase, inputStyle } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/hooks";

const EMAIL_KEY = "dual-lens-email"; // only the address, never the password

export function LoginForm() {
  const { login } = useAuth();
  const { busy, error, run } = useAction();
  const emailInput = useRef<HTMLInputElement>(null);
  const [shown, setShown] = useState(false);
  const [remember, setRemember] = useState(false);
  const EyeIcon = shown ? EyeOff : Eye;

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
    <form onSubmit={submit} className="space-y-4" aria-busy={busy}>
      <Field label="Email">
        <input ref={emailInput} name="email" type="email" autoComplete="username" required autoFocus
          placeholder="you@example.com" aria-invalid={error !== null} className={`${inputStyle} h-10`} />
      </Field>
      <div className="relative">
        <Field label="Password">
          <input name="password" type={shown ? "text" : "password"} autoComplete="current-password" required
            aria-invalid={error !== null} className={`${fieldBase} mt-1.5 h-10 w-full pl-3 pr-11`} />
        </Field>
        <button type="button" aria-label={shown ? "Hide password" : "Show password"} aria-pressed={shown} onClick={() => setShown(!shown)}
          className="absolute bottom-0.5 right-0.5 flex size-9 items-center justify-center rounded-md text-muted transition-colors hover:text-ink">
          <EyeIcon aria-hidden className="size-4" />
        </button>
      </div>
      <label className="flex w-fit items-center gap-2.5 text-sm text-soft">
        <input type="checkbox" className="check" checked={remember} onChange={(event) => setRemember(event.target.checked)} />
        Remember my email on this device
      </label>
      <Alert>{error}</Alert>
      <Button type="submit" busy={busy} className="h-11 w-full bg-ink text-white hover:bg-[#2a2d33]">{busy ? "Signing in…" : "Sign in"}</Button>
    </form>
  );
}
