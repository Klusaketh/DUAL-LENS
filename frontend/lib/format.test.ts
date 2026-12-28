import assert from "node:assert/strict";
import { test } from "node:test";
import { findingText, reasonText, secretsText } from "./format.ts";

test("the place of a hidden instruction is readable", () => {
  const text = (source: string, location: number | null, ...patterns: string[]) => findingText({ source, location, patterns });
  assert.equal(text("report.pdf (page)", 3, "demand_score"), "report.pdf, page 3: asks for a score");
  assert.equal(text("repo/src/app (old).py (start line)", 61, "address_ai_judge"), "src/app (old).py, from line 61: speaks to an AI");
  assert.equal(text("project_description", null, "fake_role", "new_pattern"), "Project description: gives the AI a new role, New pattern");
  assert.equal(text("repo/ignore_the_rules.md (file name)", null, "ignore_instructions"), "ignore_the_rules.md (file name): asks to ignore the rules");
});

test("removed secrets are counted by kind and never shown", () => {
  assert.equal(secretsText({ private_key: 1 }), "1 private key");
  assert.equal(secretsText({ private_key: 1, api_key: 3, password: 2 }), "1 private key, 3 API keys and 2 passwords");
  assert.equal(secretsText({ password: 0 }), "");
  assert.equal(secretsText(undefined), "");
  assert.match(reasonText("SANITIZATION_FAILED"), /nothing was sent/);
  assert.match(reasonText("FILE_HELD"), /virus check .* nothing was sent/);
});
