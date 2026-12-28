import assert from "node:assert/strict";
import { test } from "node:test";
import type { EvidenceFile } from "@/types/api";
import { categoryText, fileNote, fileUse, removedText } from "./evidence.ts";

const file = (changes: Partial<EvidenceFile>): EvidenceFile => ({
  id: "F001", path: "repo/a.py", origin: "repository", category: "backend", language: "Python", status: "ACCEPTED", reason: "",
  files: 1, size_bytes: 10, fingerprint: "git:1", redactions: {}, characters_read: 100, characters_used: 100, evidence: ["line 1-30"], ...changes,
});

test("every file says what the evaluators saw of it", () => {
  assert.equal(fileUse(file({})), "used");
  assert.equal(fileUse(file({ characters_used: 40 })), "partly");
  assert.equal(fileUse(file({ characters_used: 0, evidence: [] })), "left_out");
  assert.equal(fileUse(file({ characters_read: 0, characters_used: 0 })), "not_read");
});

test("the note names the places, or the reason", () => {
  assert.equal(fileNote(file({ evidence: ["page 1-3, 7", "notes 2"] })), "page 1-3, 7; notes 2");
  assert.equal(fileNote(file({ characters_used: 0, evidence: [] })), "longer than the size limit allows");
  assert.equal(fileNote(file({ characters_read: 0, characters_used: 0, evidence: [], reason: "installed packages", files: 1840 })),
    "installed packages. 1,840 files");
  assert.equal(fileNote(file({ redactions: { password: 1, name: 2 } })), "line 1-30. 1 password and 2 personal details removed");
});

test("removed values are only counted", () => {
  assert.equal(removedText({}), "");
  assert.equal(removedText({ api_key: 2, private_key: 1 }), "2 API keys and 1 private key removed");
  assert.equal(removedText({ email: 1 }), "1 personal detail removed");
});

test("the kinds of files have readable names", () => {
  assert.equal(categoryText("ai"), "AI and ML");
  assert.equal(categoryText("database"), "Database");
});
