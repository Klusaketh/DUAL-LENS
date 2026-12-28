import assert from "node:assert/strict";
import { test } from "node:test";
import { contentSecurityPolicy } from "./csp.ts";

const rule = (policy: string, name: string) =>
  policy.split("; ").find((part) => part.startsWith(`${name} `) || part === name) ?? "";

const hosted = contentSecurityPolicy("abc", {
  development: false, servers: ["https://api.example/api/v1", "https://login.example", undefined, ""],
});

test("only scripts of this page view run", () => {
  assert.equal(rule(hosted, "script-src"), "script-src 'self' 'nonce-abc' 'strict-dynamic'");
  assert.doesNotMatch(rule(hosted, "script-src"), /unsafe/);
  assert.doesNotMatch(rule(hosted, "style-src"), /unsafe/);
});

test("data can only go to the API and to the login service", () => {
  assert.equal(rule(hosted, "connect-src"), "connect-src 'self' https://api.example https://login.example");
  assert.equal(rule(hosted, "form-action"), "form-action 'self'");
});

test("no frames, no plugins, no other base address", () => {
  for (const name of ["object-src", "frame-src", "frame-ancestors"]) assert.equal(rule(hosted, name), `${name} 'none'`);
  assert.equal(rule(hosted, "base-uri"), "base-uri 'self'");
});

test("https is only demanded when the servers use it", () => {
  assert.equal(rule(hosted, "upgrade-insecure-requests"), "upgrade-insecure-requests");
  const laptop = contentSecurityPolicy("abc", { development: false, servers: ["http://localhost:8000/api/v1"] });
  assert.equal(rule(laptop, "upgrade-insecure-requests"), "");
});

test("eval is only allowed during development", () => {
  const development = contentSecurityPolicy("abc", { development: true, servers: [] });
  assert.match(rule(development, "script-src"), /unsafe-eval/);
});
