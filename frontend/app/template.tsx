"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { PUBLIC_PAGES } from "@/components/navigation";

/**
 * Next.js mounts this again on every page change, so each application page fades in.
 * The website and the login page fill the whole screen with their own layout.
 */
export default function PageTransition({ children }: { children: ReactNode }) {
  if (PUBLIC_PAGES.includes(usePathname())) return children;
  return <div className="animate-enter space-y-6">{children}</div>;
}
