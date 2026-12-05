"use client";

import { GeistSans } from "geist/font/sans";
import { useEffect } from "react";
import "./globals.css";

/** The last safety net, when even the frame of the application fails. It replaces the root layout. */
export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => console.error("[Dual Lens] The application frame failed", error), [error]);
  return (
    <html lang="en" className={GeistSans.variable}>
      <body className="min-h-screen bg-canvas font-sans text-ink">
        <title>Something went wrong | Dual Lens</title>
        <main role="alert" className="mx-auto flex min-h-dvh max-w-lg flex-col items-center justify-center px-4 text-center">
          <h1 className="text-xl font-semibold tracking-tight">Dual Lens could not start</h1>
          <p className="mt-2 text-sm leading-relaxed text-muted">
            The page failed to load. Nothing on the server was changed. Try again, or reload the page.
          </p>
          <div className="mt-7 flex gap-2">
            <button type="button" onClick={retry}
              className="h-9 rounded-lg bg-brand px-3.5 text-sm font-medium text-white hover:bg-brand-hover">Try again</button>
            <a href="/" className="flex h-9 items-center rounded-lg border border-line bg-surface px-3.5 text-sm font-medium hover:bg-subtle">
              Go to the website
            </a>
          </div>
        </main>
      </body>
    </html>
  );
}
