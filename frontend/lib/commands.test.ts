// Run with: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { searchItems } from "./commands.ts";

const items = [
  { title: "Submissions", keywords: "projects teams" },
  { title: "Human reviews", keywords: "manual judge" },
  { title: "Smart Campus Energy Monitor", keywords: "Team Volt · Smart Solutions Challenge" },
  { title: "Reports", keywords: "statistics csv export" },
  { title: "Rural Telehealth Connect", keywords: "Team Care" },
];
const titles = (query: string, limit?: number) => searchItems(items, query, limit).map((item) => item.title);

test("an empty query keeps every item in its order", () => {
  assert.deepEqual(titles(""), items.map((item) => item.title));
  assert.deepEqual(titles("   "), items.map((item) => item.title));
});

test("title start, then word start, then keywords", () => {
  // "Reports" starts with "re", "Human reviews" has a word that does, "Rural Telehealth" matches only by "Team Care".
  assert.deepEqual(titles("re"), ["Reports", "Human reviews", "Rural Telehealth Connect"]);
});

test("every word must match, in the title or the keywords", () => {
  assert.deepEqual(titles("smart energy"), ["Smart Campus Energy Monitor"]);
  assert.deepEqual(titles("volt"), ["Smart Campus Energy Monitor"]);
  assert.deepEqual(titles("smart care"), []);
});

test("matching ignores case and accents", () => {
  assert.deepEqual(titles("TELEHEALTH"), ["Rural Telehealth Connect"]);
  assert.deepEqual(titles("répörts"), ["Reports"]);
});

test("a keyword match ranks below a title match", () => {
  assert.deepEqual(titles("csv"), ["Reports"]);
  const both = searchItems([{ title: "Export", keywords: "" }, { title: "Reports", keywords: "export" }], "export");
  assert.deepEqual(both.map((item) => item.title), ["Export", "Reports"]);
});

test("the limit cuts the list after ranking", () => {
  assert.equal(titles("", 2).length, 2);
  assert.deepEqual(titles("r", 1), ["Reports"]);
});

test("no match gives an empty list", () => {
  assert.deepEqual(titles("does not exist"), []);
});
