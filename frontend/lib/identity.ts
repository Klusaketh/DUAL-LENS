import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export const hosted = process.env.NEXT_PUBLIC_AUTH_MODE === "supabase";
let client: SupabaseClient | undefined;

export function identity() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) throw new Error("Sign-in configuration is incomplete.");
  return client ??= createClient(url, key, { auth: { storage: window.sessionStorage, flowType: "pkce" } });
}
