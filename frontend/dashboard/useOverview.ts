"use client";

import { useCallback } from "react";
import { api } from "@/lib/api";
import { useLoad } from "@/lib/hooks";
import type { AuditEntry, Hackathon, HackathonReport, Page, Role } from "@/types/api";

export interface Overview {
  hackathons: Hackathon[];
  reports: HackathonReport[];
  activity: AuditEntry[];
}

const RECENT = 6;

async function loadActivity(role: Role, hackathons: Hackathon[]): Promise<AuditEntry[]> {
  const load = (query: string) => api.get<Page<AuditEntry>>(`/audit-logs?limit=${RECENT}${query}`);
  // Admins may read the whole log, organizers only the log of their own hackathons.
  const pages = await Promise.all(role === "admin" ? [load("")] : hackathons.map((item) => load(`&hackathon_id=${item.id}`)));
  return pages.flatMap((page) => page.items).sort((a, b) => b.sequence_no - a.sequence_no).slice(0, RECENT);
}

/**
 * All hackathons with their reports (organizers: their own, admins: all). With `withActivity`,
 * also the newest audit entries. Loads again often while evaluations are running.
 */
export function useOverview(role: Role, withActivity = false) {
  const load = useCallback(async (): Promise<Overview> => {
    const { items: hackathons } = await api.get<Page<Hackathon>>("/hackathons?limit=100");
    const [reports, activity] = await Promise.all([
      Promise.all(hackathons.map((item) => api.get<HackathonReport>(`/reports/hackathons/${item.id}`))),
      withActivity ? loadActivity(role, hackathons) : Promise.resolve([]),
    ]);
    return { hackathons, reports, activity };
  }, [role, withActivity]);
  return useLoad(load, ({ reports }) => (reports.some((item) => item.evaluating + item.awaiting_verification > 0) ? 2000 : 15_000));
}
