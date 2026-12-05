import type { Metadata } from "next";
import { NotFoundView } from "@/components/NotFound";

export const metadata: Metadata = { title: "Page not found" };

/** Every address that does not exist. Logged-in users keep their sidebar around it. */
export default function NotFound() {
  return <NotFoundView />;
}
