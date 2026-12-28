"use client";

import { SecurityPanel } from "@/dashboard/SecurityPanel";
import { RequireRole } from "@/lib/auth";

export default function SecurityPage() {
  return (
    <RequireRole roles={["admin"]}>
      <SecurityPanel />
    </RequireRole>
  );
}
