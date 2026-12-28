import assert from "node:assert/strict";
import { test } from "node:test";
import type { SimilarPair } from "@/types/api";
import { codeNote, comparedText, notCompared, percent, quietText, strength, textNote } from "./similarity.ts";

const pair = (changes: Partial<SimilarPair>): SimilarPair => ({
  first: { id: "1", title: "Halls", team: "A" }, second: { id: "2", title: "Crops", team: "B" }, level: "low",
  documents: null, presentation: null, readme: null, code: null, equal_documents: 0, equal_files: 0, review: null, ...changes,
});
const text = (same_words: number, word_for_word: number) => ({ same_words, word_for_word, level: "low" as const });

test("the lenses move with the highest number", () => {
  assert.equal(strength(pair({})), 0);
  assert.equal(strength(pair({ documents: text(12.4, 0), readme: text(3, 30.5) })), 30.5);
  assert.equal(strength(pair({ code: { of_first: 8, of_second: 61, same_names: true, level: "high" } })), 61);
  assert.equal(strength(pair({ equal_documents: 1 })), 100);
});

test("small numbers keep one digit, zero stays zero", () => {
  assert.deepEqual([0, 0.4, 3, 9.96, 61.5, 100].map(percent), ["0%", "0.4%", "3%", "10%", "62%", "100%"]);
});

test("the notes say what kind of similarity it is", () => {
  assert.equal(textNote(text(40, 0)), "no equal passage");
  assert.equal(textNote(text(40, 12.2)), "12% word for word");
  assert.equal(codeNote({ of_first: 0, of_second: 0, same_names: true, level: "low" }), "nothing in common");
  assert.equal(codeNote({ of_first: 90, of_second: 20, same_names: false, level: "high" }), "the same structure, other names");
});

test("without a notable pair the text names the highest one", () => {
  assert.equal(quietText([], { pairs: 0, compared: 0 }), "0 pairs were compared.");
  assert.equal(quietText([pair({ documents: text(12, 0) }), pair({})], { pairs: 1, compared: 1 }),
    "1 pair was compared. The highest number is 12%, for Halls and Crops.");
});

test("a pair that could not be compared is not a pair with 0%", () => {
  assert.equal(comparedText({ pairs: 10, compared: 6 }), "6 of 10 pairs were compared");
  assert.equal(comparedText({ pairs: 15, compared: 15 }), "15 pairs were compared");
  assert.equal(comparedText({ pairs: 1, compared: 0 }), "0 of 1 pair was compared");
  const zero = { of_first: 0, of_second: 0, same_names: true, level: "low" as const };
  assert.deepEqual(notCompared(pair({ documents: text(0, 0), code: zero })), ["slides", "README"]);
  assert.deepEqual(notCompared(pair({})), ["documents", "slides", "README", "code"]);
});
