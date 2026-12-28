import type { Metadata } from "next";
import { PrivacyNoticePage } from "@/site/PrivacyNotice";

export const metadata: Metadata = { title: "Privacy" };

export default function PrivacyPage() {
  return <PrivacyNoticePage />;
}
