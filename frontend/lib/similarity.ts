// Turns the numbers of the similarity check into readable text.

import type { CodeMeasure, SimilarityLevel, SimilarityReviewStatus, SimilarPair, TextMeasure } from "@/types/api";

export const LEVEL_TEXT: Record<SimilarityLevel, string> = { high: "High", medium: "Medium", low: "Low" };
/** Amber means "a person should look", as everywhere in Dual Lens. Never red: a number accuses nobody. */
export const LEVEL_STATUS: Record<SimilarityLevel, string> = { high: "pending", medium: "queued", low: "calm" };

export const REVIEW_TEXT: Record<SimilarityReviewStatus, string> = {
  open: "Not looked at", no_concern: "No concern", follow_up: "Follow up",
};
export const REVIEW_STATUS: Record<SimilarityReviewStatus, string> = { open: "calm", no_concern: "valid", follow_up: "pending" };

export const percent = (value: number) => `${value < 10 && value > 0 ? value.toFixed(1).replace(/\.0$/, "") : Math.round(value)}%`;

/** The highest number of a pair, from 0 to 100. It moves the two lenses together. */
export function strength(pair: SimilarPair): number {
  if (pair.equal_documents > 0) return 100;
  const texts = [pair.documents, pair.presentation, pair.readme].flatMap((text) => (text ? [text.same_words, text.word_for_word] : []));
  return Math.max(0, ...texts, pair.code?.of_first ?? 0, pair.code?.of_second ?? 0);
}

export function textNote(text: TextMeasure): string {
  return text.word_for_word > 0 ? `${percent(text.word_for_word)} word for word` : "no equal passage";
}

export function codeNote(code: CodeMeasure): string {
  if (Math.max(code.of_first, code.of_second) === 0) return "nothing in common";
  return code.same_names ? "the same code" : "the same structure, other names";
}

/** "6 of 10 pairs were compared". The others have nothing that could be compared, which is not the same as 0%. */
export function comparedText({ pairs, compared }: { pairs: number; compared: number }): string {
  return `${compared === pairs ? pairs : `${compared} of ${pairs}`} ${pairs === 1 ? "pair was" : "pairs were"} compared`;
}

/** What one of the two projects does not have, so there is no number for it. */
export function notCompared(pair: SimilarPair): string[] {
  const kinds: [string, unknown][] = [["documents", pair.documents], ["slides", pair.presentation], ["README", pair.readme], ["code", pair.code]];
  return kinds.filter(([, measure]) => !measure).map(([kind]) => kind);
}

/** Of a pair that is not worth a look, the highest one tells the reader how normal the hackathon is. */
export function quietText(pairs: SimilarPair[], coverage: { pairs: number; compared: number }): string {
  const highest = pairs.reduce<SimilarPair | null>((best, pair) => (!best || strength(pair) > strength(best) ? pair : best), null);
  const number = `${comparedText(coverage)}.`;
  return highest ? `${number} The highest number is ${percent(strength(highest))}, for ${highest.first.title} and ${highest.second.title}.` : number;
}
