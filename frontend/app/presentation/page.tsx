import type { Metadata } from "next";
import { Demo } from "@/presentation/Demo";

export const metadata: Metadata = { title: "Presentation" };

export default function PresentationPage() {
  return <Demo home="/" />;
}
