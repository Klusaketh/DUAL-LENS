import assert from "node:assert/strict";
import { test } from "node:test";
import { belongsToThisTab } from "./identity.ts";

const own = JSON.stringify({ access_token: "token-of-this-tab", refresh_token: "r" });

test("a login of this tab counts", () => {
  assert.equal(belongsToThisTab({ access_token: "token-of-this-tab" }, own), true);
});

test("a login or logout in another tab changes nothing here", () => {
  assert.equal(belongsToThisTab({ access_token: "token-of-another-tab" }, own), false);
  assert.equal(belongsToThisTab({ access_token: "token-of-another-tab" }, null), false);
  assert.equal(belongsToThisTab(null, own), false);
});

test("a logout of this tab counts", () => {
  assert.equal(belongsToThisTab(null, null), true);
});
