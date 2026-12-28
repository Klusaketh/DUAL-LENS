import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

const root = join(import.meta.dirname, "..");
const pages = readdirSync(root, { recursive: true, encoding: "utf8" })
  .filter((file) => file.endsWith(".tsx") && !file.startsWith("node_modules") && !file.startsWith(".next"));

/** An address stays in the browser history, in server logs and in links that people share. */
test("no password or login token is ever put into an address", () => {
  const code = readdirSync(root, { recursive: true, encoding: "utf8" })
    .filter((file) => /\.tsx?$/.test(file) && !/^(node_modules|\.next)/.test(file) && !file.endsWith(".test.ts"));
  const secret = "(password|passcode|token|access_token|refresh_token|authorization|secret)";
  const inAddress = new RegExp(`[?&]${secret}=|(searchParams|query|params)\\.(set|append)\\(["'\`]${secret}`, "i");
  assert.ok(code.length > 80);
  assert.deepEqual(code.filter((file) => inAddress.test(readFileSync(join(root, file), "utf8"))), []);
  assert.ok(inAddress.test("`/login?password=${value}`") && inAddress.test('query.set("token", value)')); // the rule itself works
});

/** Without it, a form that is sent before the page has loaded puts the password into the address bar. */
test("every form uses POST", () => {
  const wrong = pages.filter((file) =>
    (readFileSync(join(root, file), "utf8").match(/<form\b[^>]*>?/g) ?? []).some((tag) => !tag.includes('method="post"')));
  assert.ok(pages.length > 50);
  assert.deepEqual(wrong, []);
});
