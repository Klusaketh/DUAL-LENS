import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js";

export const hosted = process.env.NEXT_PUBLIC_AUTH_MODE === "supabase";
const STORAGE_KEY = "dual-lens-login"; // in the sessionStorage, so every browser tab has its own login
let client: SupabaseClient | undefined;

export function identity() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) throw new Error("Sign-in configuration is incomplete.");
  return client ??= createClient(url, key, {
    auth: { storage: window.sessionStorage, storageKey: STORAGE_KEY, flowType: "pkce" },
  });
}

/**
 * The login library also reports the logins and logouts of all other tabs. Without this check, a login as
 * another person in a second tab would take over the first tab.
 */
export function belongsToThisTab(
  session: Pick<Session, "access_token"> | null,
  stored: string | null = window.sessionStorage.getItem(STORAGE_KEY),
): boolean {
  return session ? stored !== null && stored.includes(session.access_token) : stored === null;
}
