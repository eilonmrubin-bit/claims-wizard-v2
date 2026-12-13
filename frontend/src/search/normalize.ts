/**
 * Hebrew text normalisation for the in-app search.
 * Spelling differences must not hide a match: niqqud, quote marks (אש"ל / אש״ל / אשל),
 * final letters, prefixes (ה, ו, ב, ל, מ, ש, כ) and plural endings are folded away.
 */

const FINALS: Record<string, string> = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };
const PREFIX_LETTERS = 'הובלמשכ';

/** Lower-case, no niqqud or quote marks, regular letters instead of final ones, single spaces. */
export function normalize(text: string): string {
  return text
    .toLowerCase()
    .replace(/[֑-ׇ]/g, '') // niqqud and cantillation
    .replace(/["'`׳״‘’“”]/g, '') // quote marks and geresh/gershayim
    .replace(/[ךםןףץ]/g, (c) => FINALS[c])
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

export function tokens(text: string): string[] {
  const n = normalize(text);
  return n ? n.split(' ') : [];
}

/**
 * The forms a word can be compared by: the word, without one or two prefix letters,
 * and without a plural ending (ים / ות). Short words keep their letters.
 */
export function variants(word: string): string[] {
  const out = new Set([word]);
  const bases = [word];
  if (word.length >= 4 && PREFIX_LETTERS.includes(word[0])) {
    bases.push(word.slice(1));
    if (word.length >= 5 && PREFIX_LETTERS.includes(word[1])) bases.push(word.slice(2));
  }
  for (const b of bases) {
    out.add(b);
    if (b.length >= 4 && (b.endsWith('ימ') || b.endsWith('ות'))) out.add(b.slice(0, -2));
    // Construct state: ימי / שעות → ימ / שע are too short; drop a trailing י only on long words
    if (b.length >= 5 && b.endsWith('י')) out.add(b.slice(0, -1));
  }
  return [...out];
}

/** Levenshtein distance, stopping early once it passes max. */
export function editDistance(a: string, b: string, max = 2): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    let rowMin = i;
    for (let j = 1; j <= b.length; j++) {
      const v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      cur.push(v);
      if (v < rowMin) rowMin = v;
    }
    if (rowMin > max) return max + 1;
    prev = cur;
  }
  return prev[b.length];
}
