"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { HOME, useAuth } from "@/lib/auth";

/** Opens the login page, or the own dashboard when this tab is already signed in. */
export function PlatformLink({ className, children, signedIn }: { className: string; children: ReactNode; signedIn?: ReactNode }) {
  const { user } = useAuth();
  return <Link href={user ? HOME[user.role] : "/login"} className={className}>{user && signedIn ? signedIn : children}</Link>;
}
