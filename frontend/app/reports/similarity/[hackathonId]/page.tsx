"use client";

import { useParams } from "next/navigation";
import { RequireRole } from "@/lib/auth";
import { SimilarityPanel } from "@/similarity/SimilarityPanel";

export default function SimilarityPage() {
  const { hackathonId } = useParams<{ hackathonId: string }>();
  return (
    <RequireRole roles={["organizer", "admin"]}>
      <SimilarityPanel hackathonId={hackathonId} />
    </RequireRole>
  );
}
