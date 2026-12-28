import assert from "node:assert/strict";
import { test } from "node:test";
import { backupText, eventText } from "./security.ts";

const backup = { tested_at: "2026-12-28T00:00:00Z", made_at: null, documents: 6, missing_documents: 0, test_seconds: 1.4 };

test("a number that we cannot see is unknown, not zero", () => {
  const event = { kind: "failed_logins", last_day: 0, last_week: 2 };
  assert.deepEqual(eventText(event, true), { value: 0, note: "last 24 hours, 2 in 7 days" });
  assert.deepEqual(eventText(event, false), { value: "Unknown", note: "only in the log of Supabase" });
});

test("the last tested backup says what is missing and how long a restore takes", () => {
  assert.equal(backupText(backup), "6 documents, none missing, restored in 1.4 s");
  assert.equal(backupText({ ...backup, documents: 1, missing_documents: 1, test_seconds: 300 }), "1 document, 1 missing, restored in 5 min");
  // Copies that were tested before version 2.1 did not write this down.
  assert.equal(backupText({ ...backup, missing_documents: null, test_seconds: null }), "6 documents, missing documents unknown, duration unknown");
});
