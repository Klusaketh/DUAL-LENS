// Turns the list of files in an evidence package into readable text.

import { label, secretsText } from "./format.ts";
import type { EvidenceFile } from "@/types/api";

const CATEGORIES: Record<string, string> = {
  ai: "AI and ML", tests: "Tests", data: "Data", other: "Other", dependencies: "Packages",
};

export function categoryText(category: string): string {
  return CATEGORIES[category] ?? label(category);
}

export type FileUse = "used" | "partly" | "left_out" | "not_read";

/** What the evaluators saw of a file. */
export function fileUse(file: EvidenceFile): FileUse {
  if (file.characters_read === 0) return "not_read";
  if (file.characters_used === 0) return "left_out";
  return file.characters_used < file.characters_read ? "partly" : "used";
}

export const USE_TEXT: Record<FileUse, string> = {
  used: "Given to both", partly: "Partly", left_out: "Left out", not_read: "Not read",
};

/** The places that both evaluators received, or the reason why there are none. */
export function fileNote(file: EvidenceFile): string {
  const use = fileUse(file);
  const parts = [
    use === "left_out" ? "longer than the size limit allows" : file.evidence.join("; "),
    file.reason,
    file.files > 1 ? `${file.files.toLocaleString("en")} files` : "",
    removedText(file.redactions),
  ];
  return parts.filter(Boolean).join(". ");
}

/** "1 password and 2 names removed" */
export function removedText(redactions: Record<string, number>): string {
  const secretKinds = ["private_key", "api_key", "password", "login_token"];
  const secrets = secretsText(Object.fromEntries(Object.entries(redactions).filter(([kind]) => secretKinds.includes(kind))));
  const identities = Object.entries(redactions).filter(([kind]) => !secretKinds.includes(kind)).reduce((sum, [, count]) => sum + count, 0);
  const names = identities ? `${identities} ${identities === 1 ? "personal detail" : "personal details"}` : "";
  const all = [secrets, names].filter(Boolean).join(" and ");
  return all ? `${all} removed` : "";
}
