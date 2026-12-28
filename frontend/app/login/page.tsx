import type { Metadata } from "next";
import Link from "next/link";
import { Brand } from "@/components/Logo";
import { MockBanner } from "@/components/Shell";
import { AccountForm } from "@/login/AccountForm";
import { BrandPanel } from "@/login/BrandPanel";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <div className="grid min-h-dvh bg-canvas lg:grid-cols-[1.1fr_1fr]">
      <BrandPanel />
      <div className="flex min-w-0 flex-col">
        <aside aria-label="Mode of this server"><MockBanner /></aside>
        <main className="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
          <div className="dl-login-card">
            <div className="mb-8 flex items-center gap-4 lg:hidden">
              <Link href="/" aria-label="Dual Lens website"><Brand /></Link>
            </div>
            <AccountForm />
            <Link href="/presentation" className="mt-6 block border-t border-line pt-5 text-center text-sm font-medium text-brand-ink hover:underline">Explore the demo without an account →</Link>
          </div>
        </main>
        <footer className="flex justify-center gap-6 px-5 pb-6 text-[0.8125rem] text-muted">
          <Link href="/" className="hover:text-ink">Website</Link>
          <Link href="/privacy" className="hover:text-ink">Privacy</Link>
        </footer>
      </div>
    </div>
  );
}
