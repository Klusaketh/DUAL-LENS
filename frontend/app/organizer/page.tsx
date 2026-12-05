"use client";

import { Dashboard } from "@/dashboard/Dashboard";
import { RequireRole } from "@/lib/auth";

export default function OrganizerDashboardPage() {
  return (
    <RequireRole roles={["organizer"]}>
      <Dashboard role="organizer" />
    </RequireRole>
  );
}
