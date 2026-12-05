// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError } from "./api.ts";
import { describeProblem } from "./errors.ts";

const kindOf = (status: number, code = "X") => describeProblem(new ApiError(status, code, "Server text.")).kind;

test("connection problems can be tried again", () => {
  for (const code of ["OFFLINE", "TIMEOUT", "NETWORK"]) {
    const problem = describeProblem(new ApiError(0, code, "x"));
    assert.equal(problem.retry, true, code);
  }
  assert.equal(kindOf(0, "OFFLINE"), "offline");
  assert.equal(kindOf(0, "TIMEOUT"), "timeout");
  assert.equal(kindOf(0, "NETWORK"), "unreachable");
});

test("every HTTP status has its own kind", () => {
  assert.equal(kindOf(401), "session");
  assert.equal(kindOf(403), "forbidden");
  assert.equal(kindOf(404), "not_found");
  assert.equal(kindOf(409), "conflict");
  assert.equal(kindOf(422), "invalid");
  assert.equal(kindOf(429), "rate_limited");
  assert.equal(kindOf(500), "server");
  assert.equal(kindOf(503), "server");
});

test("answers that would repeat the same refusal are not offered again", () => {
  for (const status of [401, 403, 404, 409, 422]) {
    assert.equal(describeProblem(new ApiError(status, "X", "x")).retry, false, String(status));
  }
  assert.equal(describeProblem(new ApiError(500, "X", "x")).retry, true);
  assert.equal(describeProblem(new ApiError(429, "X", "x")).retry, true);
});

test("the server's own message is kept where it helps", () => {
  assert.equal(describeProblem(new ApiError(403, "FORBIDDEN", "Only the organizer can do this.")).message, "Only the organizer can do this.");
  assert.match(describeProblem(new ApiError(404, "NOT_FOUND", "Submission not found.")).message, /^Submission not found\./);
});

test("server details are never shown, only the reference", () => {
  const problem = describeProblem(new ApiError(500, "INTERNAL_ERROR", "Traceback: secret", [], "req-123"));
  assert.doesNotMatch(problem.message, /secret/);
  assert.equal(problem.reference, "req-123");
});

test("errors that are not from the server", () => {
  assert.equal(describeProblem(new Error("Boom")).kind, "unknown");
  assert.equal(describeProblem(new Error("Boom")).message, "Boom");
  assert.equal(describeProblem("a string").message, "An unexpected error happened.");
});
