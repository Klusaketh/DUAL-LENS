"use client";

import { ArrowLeft, LayoutDashboard, LogIn } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/Logo";
import { ButtonLink, Kbd } from "@/components/ui";
import { HOME, useAuth } from "@/lib/auth";
import { useModLabel } from "@/lib/keyboard";

/** Two lenses that do not meet: there is nothing at this address to agree on. */
function ApartLenses() {
  return (
    <svg viewBox="0 0 120 56" aria-hidden className="h-14 w-30" fill="none">
      <circle cx="28" cy="28" r="22" className="stroke-eval-a" strokeWidth="2" />
      <circle cx="92" cy="28" r="22" className="stroke-eval-b" strokeWidth="2" />
      <path d="M53 28h14" className="stroke-line-strong" strokeWidth="2" strokeDasharray="2 4" strokeLinecap="round" />
    </svg>
  );
}

export function NotFoundView() {
  const { user, ready } = useAuth();
  const mod = useModLabel();
  const Frame = user ? "section" : "main"; // signed in, the page frame already has a <main>
  return (
    <Frame aria-labelledby="not-found-title" className="mx-auto flex min-h-[70dvh] max-w-xl flex-col items-center justify-center px-4 py-16 text-center">
      {ready && !user && <Link href="/" className="mb-14"><Logo /></Link>}
      <ApartLenses />
      <p className="mt-8 text-sm text-muted">Error 404</p>
      <h1 id="not-found-title" className="mt-3 text-balance text-[2rem] font-semibold leading-tight tracking-tight">
        This page does not exist
      </h1>
      <p className="mt-3 max-w-sm text-sm leading-relaxed text-muted">
        The address may be mistyped, or the page has moved. Nothing was changed.
      </p>
      <div className="mt-8 flex min-h-9 flex-wrap justify-center gap-2">
        {ready && (user ? (
          <ButtonLink look="primary" href={HOME[user.role]}><LayoutDashboard aria-hidden className="size-4" /> Go to your start page</ButtonLink>
        ) : (
          <ButtonLink look="primary" href="/login"><LogIn aria-hidden className="size-4" /> Log in</ButtonLink>
        ))}
        <ButtonLink href="/"><ArrowLeft aria-hidden className="size-4" /> Back to the website</ButtonLink>
      </div>
      {user && (
        <p className="mt-8 flex flex-wrap items-center justify-center gap-1.5 text-xs text-muted">
          Looking for a project or a hackathon? Press <Kbd>{mod}</Kbd><Kbd>K</Kbd> to search.
        </p>
      )}
    </Frame>
  );
}
