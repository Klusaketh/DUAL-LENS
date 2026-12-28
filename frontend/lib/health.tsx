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

/** False in the demo and as long as the team has not switched it on. */
export function useSecondFactorOffered(): boolean {
  return useContext(HealthContext)?.second_factor ?? false;
}

/** False until the team has approved project archives. */
export function useZipUploads(): boolean {
  return useContext(HealthContext)?.zip_uploads ?? false;
}

export function useMockMode(): boolean {
  return useContext(HealthContext)?.ai_mode === "mock";
}
