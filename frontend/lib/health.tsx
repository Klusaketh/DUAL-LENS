"use client";

import { createContext, useContext, type ReactNode } from "react";
import { useApi } from "@/lib/hooks";
import type { Health } from "@/types/api";

const HealthContext = createContext<Health | null>(null);

/** Loads the server state once, so every page knows whether scores are real or scripted. */
export function HealthProvider({ children }: { children: ReactNode }) {
  const { data } = useApi<Health>("/health");
  return <HealthContext.Provider value={data}>{children}</HealthContext.Provider>;
}

export function useMockMode(): boolean {
  return useContext(HealthContext)?.ai_mode === "mock";
}
