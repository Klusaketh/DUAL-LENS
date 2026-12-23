import { ArrowLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { LogoMark } from "@/components/Logo";
import { MockBanner } from "@/components/Shell";
import { BrandPanel } from "@/login/BrandPanel";
import { AccountForm } from "@/login/AccountForm";
import { delay } from "@/site/nav";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <div className="site flex min-h-dvh flex-col bg-canvas">
      <MockBanner />
      <div className="grid flex-1 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <BrandPanel />
        <div className="flex flex-col items-center justify-center px-4 py-10 sm:px-6">
          <div className="w-full max-w-[25rem]">
            <Link href="/" className="group mb-8 inline-flex items-center gap-1.5 text-sm text-muted transition-colors hover:text-ink">
              <ArrowLeft aria-hidden className="size-4 transition-transform duration-300 group-hover:-translate-x-0.5" /> Back to the website
            </Link>
            {/* Phones and tablets have no brand panel, so the name stands above the form. */}
            <div className="mb-8 lg:hidden">
              <LogoMark className="size-9" />
              <p className="mt-4 text-[1.75rem] font-semibold leading-tight tracking-[-0.03em]">Two Perspectives.<br />One Fair Evaluation<span className="text-brand">.</span></p>
            </div>
            <div className="fade-up rounded-2xl border border-line bg-surface p-6 shadow-[0_1px_2px_rgb(23_25_29/0.04),0_24px_60px_rgb(23_25_29/0.07)] sm:p-8" style={delay(150)}>
              <h1 className="text-[1.375rem] font-semibold tracking-tight">Welcome back</h1>
              <p className="mb-7 mt-1 text-sm text-muted">Sign in to your hackathon evaluation platform.</p>
              <AccountForm />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
