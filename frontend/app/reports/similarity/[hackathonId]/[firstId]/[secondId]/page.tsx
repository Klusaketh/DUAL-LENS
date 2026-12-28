"use client";

import { useParams } from "next/navigation";
import { RequireRole } from "@/lib/auth";
import { PairView } from "@/similarity/PairView";

export default function SimilarPairPage() {
  const params = useParams<{ hackathonId: string; firstId: string; secondId: string }>();
  return (
    <RequireRole roles={["organizer", "admin"]}>
      <PairView {...params} />
    </RequireRole>
  );
}
