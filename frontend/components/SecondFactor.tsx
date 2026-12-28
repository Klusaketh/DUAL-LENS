"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Field, inputStyle, Loading } from "@/components/ui";
import { useAction } from "@/lib/hooks";
import { confirmCode, startFactor, type NewFactor } from "@/lib/secondFactor";

/** The field for the 6 digits. Phones offer the right keyboard, and password managers can fill it in. */
export function CodeForm({ factorId, action, onDone }: { factorId: string; action: string; onDone: () => void }) {
  const { busy, error, run } = useAction();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code")).replace(/\s/g, "");
    void run(async () => {
      await confirmCode(factorId, code);
      onDone();
    });
  }

  return (
    <form method="post" onSubmit={submit} className="space-y-4" aria-busy={busy}>
      <Field label="Code from the app" hint="6 digits. The app shows a new code every 30 seconds.">
        <input name="code" required autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="\s*\d{3}\s?\d{3}\s*" maxLength={9}
          title="6 digits" className={`${inputStyle} h-11 font-mono text-lg tracking-[0.3em]`} />
      </Field>
      <Alert>{error}</Alert>
      <Button type="submit" busy={busy} className="h-11 w-full">{action}</Button>
    </form>
  );
}

/** Connects an authenticator app with the account: scan the picture, then type the first code. */
export function FactorSetup({ onDone }: { onDone: () => void }) {
  const [factor, setFactor] = useState<NewFactor | null>(null);
  const { error, run } = useAction();

  useEffect(() => {
    void run(async () => setFactor(await startFactor()));
  }, [run]);

  if (!factor) return error ? <Alert>{error}</Alert> : <Loading />;
  return (
    <div className="space-y-5">
      <ol className="list-decimal space-y-1 pl-5 text-sm text-soft">
        <li>Open an authenticator app on your phone, for example Google Authenticator or Microsoft Authenticator.</li>
        <li>Add an account and scan this picture.</li>
        <li>Type the code that the app shows.</li>
      </ol>
      <img src={factor.picture} alt="QR code for the authenticator app" width={176} height={176} className="mx-auto rounded-lg border border-line bg-white p-2" />
      <details className="text-sm text-soft">
        <summary className="cursor-pointer font-medium text-ink underline underline-offset-4">Cannot scan it? Show the key</summary>
        <p className="mt-2">Type this key into the app: <code className="break-all font-mono text-[0.8125rem] text-ink">{factor.key}</code></p>
      </details>
      <CodeForm factorId={factor.id} action="Connect the app" onDone={onDone} />
    </div>
  );
}
