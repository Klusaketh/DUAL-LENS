// Search for the command palette. Pure functions, so they are tested without a browser.

export interface Searchable {
  title: string;
  /** Extra words that also match, for example the team or hackathon of a project. */
  keywords?: string;
}

const normalize = (text: string) => text.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").trim();

/** Lower is better. null: the item does not match. */
function rank(item: Searchable, words: string[], phrase: string): number | null {
  const title = normalize(item.title);
  const all = `${title} ${normalize(item.keywords ?? "")}`;
  if (!words.every((word) => all.includes(word))) return null;
  if (title.startsWith(phrase)) return 0;
  if (title.split(/[^a-z0-9]+/).some((part) => part.startsWith(words[0]))) return 1;
  if (title.includes(phrase)) return 2;
  return 3;
}

/**
 * Every word of the query must appear in the title or the keywords. Titles that start with the
 * query come first; items with the same rank keep their order.
 */
export function searchItems<T extends Searchable>(items: T[], query: string, limit = Infinity): T[] {
  const phrase = normalize(query);
  if (!phrase) return items.slice(0, limit);
  const words = phrase.split(/\s+/);
  return items
    .map((item, index) => ({ item, index, score: rank(item, words, phrase) }))
    .filter((entry): entry is { item: T; index: number; score: number } => entry.score !== null)
    .sort((a, b) => a.score - b.score || a.index - b.index)
    .slice(0, limit)
    .map((entry) => entry.item);
}
