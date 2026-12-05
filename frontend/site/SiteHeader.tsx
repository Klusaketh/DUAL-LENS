"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo } from "@/components/Logo";
import { SECTIONS } from "@/site/nav";
import { PlatformLink } from "@/site/PlatformLink";

export function SiteHeader() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 8);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [open]);

  return (
    <header className={`sticky top-0 z-30 transition-[background-color,border-color] duration-300 ${scrolled || open ? "border-b border-line bg-canvas/85 backdrop-blur-md" : "border-b border-transparent"}`}>
      <div className="mx-auto flex h-16 max-w-[76rem] items-center justify-between gap-6 px-5 sm:px-8">
        <Link href="/" aria-label="Dual Lens home"><Logo /></Link>
        <nav aria-label="Website" className="hidden items-center gap-8 lg:flex">
          {SECTIONS.map((item) => (
            <a key={item.href} href={item.href}
              className="relative text-[0.8125rem] text-soft transition-colors after:absolute after:-bottom-1 after:left-0 after:h-px after:w-full after:origin-left after:scale-x-0 after:bg-ink after:transition-transform after:duration-300 hover:text-ink hover:after:scale-x-100">
              {item.text}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-1.5">
          <PlatformLink className="inline-flex h-9 items-center rounded-full border border-ink/15 bg-surface px-4 text-[0.8125rem] font-medium text-ink transition-colors hover:border-ink/40"
            signedIn="Open dashboard">Log in</PlatformLink>
          <button type="button" aria-expanded={open} aria-controls="site-menu" aria-label={open ? "Close the menu" : "Open the menu"}
            onClick={() => setOpen(!open)}
            className="flex size-9 items-center justify-center rounded-full text-soft transition-colors hover:bg-subtle lg:hidden">
            {open ? <X aria-hidden className="size-5" /> : <Menu aria-hidden className="size-5" />}
          </button>
        </div>
      </div>
      {open && (
        <nav id="site-menu" aria-label="Website" className="animate-enter border-t border-line px-5 pb-6 pt-2 sm:px-8 lg:hidden">
          {SECTIONS.map((item, index) => (
            <a key={item.href} href={item.href} onClick={() => setOpen(false)}
              className="flex items-baseline gap-4 border-b border-line py-3.5 text-lg font-medium tracking-tight">
              <span className="font-mono text-[0.6875rem] text-muted">0{index + 1}</span>{item.text}
            </a>
          ))}
        </nav>
      )}
    </header>
  );
}
