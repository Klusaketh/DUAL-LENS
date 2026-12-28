import { type NextRequest, NextResponse } from "next/server";
import { contentSecurityPolicy } from "@/lib/csp";

/** Runs before every page. A new secret number for each page view, so nobody can guess it. */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const policy = contentSecurityPolicy(nonce, {
    development: process.env.NODE_ENV === "development",
    servers: [process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1", process.env.NEXT_PUBLIC_SUPABASE_URL],
  });
  // The framework reads the policy from the request and puts the number on its own scripts and styles.
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  // Pages only: scripts, styles, fonts and pictures do not need the header.
  matcher: [{
    source: "/((?!_next/static|_next/image|.*\\.(?:svg|ico|png|webp|woff2)$).*)",
    missing: [{ type: "header", key: "next-router-prefetch" }, { type: "header", key: "purpose", value: "prefetch" }],
  }],
};
