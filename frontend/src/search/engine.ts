/**
 * Search engine: scores index entries against a query, with Hebrew-aware matching
 * (normalize.ts), typing-as-you-go prefixes, small typos, and synonym groups (synonyms.ts).
 * Pure functions: no DOM, no React state.
 */
import { editDistance, normalize, tokens, variants } from './normalize';
import { SYNONYM_GROUPS } from './synonyms';
import type { SearchEntry } from './types';

/** Question words and particles that say nothing about the subject. */
const STOP = new Set(['של', 'את', 'על', 'עמ', 'או', 'גמ', 'אמ', 'מה', 'איכ', 'כמה', 'לא', 'יש', 'זה', 'זו', 'איפה', 'מתי', 'למה', 'אני', 'רוצה', 'צריכ', 'לי', 'אל', 'עד',
  // How-to verbs: "איפה מזינים את המחוז" is a search for מחוז
  'מזינימ', 'מזינ', 'להזינ', 'ממלאימ', 'ממלא', 'למלא', 'כותבימ', 'לכתוב', 'מוצאימ', 'למצוא', 'בוחרימ', 'לבחור', 'עושימ', 'לעשות', 'מחשבימ', 'לחשב', 'משנימ', 'לשנות']);

const WEIGHT = { title: 3, keywords: 2.2, where: 0.6, text: 1 } as const;
type FieldName = keyof typeof WEIGHT;

interface Word { word: string; vars: string[] }
interface Prepared { entry: SearchEntry; fields: Record<FieldName, Word[]>; titleNorm: string; textNorm: string }

const prepWords = (s: string): Word[] => {
  const seen = new Set<string>();
  const out: Word[] = [];
  for (const w of tokens(s)) {
    if (seen.has(w)) continue;
    seen.add(w);
    out.push({ word: w, vars: variants(w) });
  }
  return out;
};

export function prepare(entries: SearchEntry[]): Prepared[] {
  return entries.map((entry) => ({
    entry,
    fields: {
      title: prepWords(entry.title),
      keywords: prepWords((entry.keywords ?? []).join(' ')),
      where: prepWords(entry.where),
      text: prepWords(entry.text ?? ''),
    },
    titleNorm: normalize(entry.title),
    textNorm: normalize(entry.text ?? ''),
  }));
}

/** How well one query word matches one entry word: 1 exact … 0 none. */
function wordScore(q: Word, e: Word, fuzzy: boolean): number {
  if (q.word === e.word) return 1;
  if (q.vars.some((v) => e.vars.includes(v))) return 0.9;
  // Typing: the start of a word (from 3 letters, so "שנ" does not find every "שנה")
  if (q.word.length >= 3 && e.vars.some((v) => v.startsWith(q.word))) return 0.75;
  if (fuzzy && q.word.length >= 4) {
    for (const qv of q.vars) for (const ev of e.vars) {
      if (qv.length < 4 || ev.length < 4) continue;
      // Two typos only in long words: "פיטור" must not find "ביטוח"
      const max = Math.min(qv.length, ev.length) >= 7 ? 2 : 1;
      const d = editDistance(qv, ev, max);
      if (d <= max) return d === 1 ? 0.55 : 0.4;
    }
  }
  return 0;
}

export interface Hit {
  entry: SearchEntry;
  score: number;
  /** Normalised entry words that matched: marked in the title and the snippet. */
  matched: Set<string>;
  /** The similar term this entry was found by, when not by the query itself. */
  via?: string;
}

/** Word pairs already compared in this search (the same words recur across entries). */
let memo = new Map<string, number>();
function cachedWordScore(q: Word, e: Word, fuzzy: boolean): number {
  const k = `${q.word}|${e.word}|${fuzzy}`;
  let v = memo.get(k);
  if (v === undefined) { v = wordScore(q, e, fuzzy); memo.set(k, v); }
  return v;
}

/** fuzzy: typo tolerance, only for the words the user typed (similar terms must match as they are). */
function scorePhrase(p: Prepared, query: Word[], fuzzy: boolean): Omit<Hit, 'entry' | 'via'> | null {
  const matched = new Set<string>();
  let sum = 0;
  let missing = 0;
  let inTitle = 0;
  for (const q of query) {
    let best = 0;
    let bestWord: string | null = null;
    if (p.fields.title.some((e) => cachedWordScore(q, e, fuzzy) >= 0.9)) inTitle++;
    for (const f of Object.keys(WEIGHT) as FieldName[]) {
      for (const e of p.fields[f]) {
        const s = cachedWordScore(q, e, fuzzy) * WEIGHT[f];
        if (s > best) { best = s; bestWord = e.word; }
        if (s > 0 && f !== 'where') matched.add(e.word);
      }
    }
    if (!bestWord) missing++;
    sum += best;
  }
  // Short queries need every word; longer ones may miss one
  if (missing > (query.length >= 3 ? 1 : 0)) return null;
  let score = sum / query.length;
  const phrase = query.map((q) => q.word).join(' ');
  // The whole title is the query (also "המחוז" for "מחוז"), or the title holds every query word
  if (inTitle === query.length && p.fields.title.length === query.length) score += 3;
  else if (inTitle === query.length) score += 1.5;
  else if (query.length > 1 && p.textNorm.includes(phrase)) score += 0.6;
  return { score, matched };
}

const queryWords = (q: string): Word[] => {
  const all = tokens(q);
  const meaningful = all.filter((w) => !STOP.has(w));
  return (meaningful.length ? meaningful : all).map((w) => ({ word: w, vars: variants(w) }));
};

interface Expansion { words: Word[]; via?: string; weight: number }

/** Matching synonym groups: the query again with the matched phrase replaced by each other phrase. */
function expand(query: Word[]): { expansions: Expansion[]; related: string[] } {
  const expansions: Expansion[] = [{ words: query, weight: 1 }];
  const related: string[] = [];
  const qNorm = query.map((q) => q.word).join(' ');
  for (const group of SYNONYM_GROUPS) {
    for (const phrase of group) {
      const pw = queryWords(phrase);
      if (!pw.length) continue;
      // Every phrase word found in the query (same word or same base), or the query is the start of the phrase
      const used = new Set<number>();
      const allFound = pw.every((w) => {
        const i = query.findIndex((q, k) => !used.has(k) && (q.word === w.word || q.vars.some((v) => w.vars.includes(v))));
        if (i < 0) return false;
        used.add(i);
        return true;
      });
      const typingIt = qNorm.length >= 3 && normalize(phrase).startsWith(qNorm) && normalize(phrase) !== qNorm;
      if (!allFound && !typingIt) continue;
      const rest = allFound ? query.filter((_, k) => !used.has(k)) : [];
      for (const other of group) {
        if (other === phrase) continue;
        expansions.push({ words: [...queryWords(other), ...rest], via: other, weight: typingIt ? 0.6 : 0.7 });
        if (!related.includes(other) && normalize(other) !== qNorm) related.push(other);
      }
      break;
    }
  }
  return { expansions, related };
}

export interface SearchResult { hits: Hit[]; related: string[] }

export function search(index: Prepared[], query: string, limit = 40): SearchResult {
  const q = queryWords(query);
  if (!q.length) return { hits: [], related: [] };
  const { expansions, related } = expand(q);
  memo = new Map();
  const hits: Hit[] = [];
  for (const p of index) {
    let best: Hit | null = null;
    for (const x of expansions) {
      const r = scorePhrase(p, x.words, !x.via);
      if (!r) continue;
      const score = r.score * x.weight * (p.entry.boost ?? 1);
      // The similar term is worth showing only when the title does not already say it
      const via = x.via && !p.titleNorm.includes(normalize(x.via)) ? x.via : undefined;
      if (!best || score > best.score) best = { entry: p.entry, score, matched: r.matched, via };
    }
    if (best && best.score >= 0.9) hits.push(best);
  }
  hits.sort((a, b) => b.score - a.score);
  return { hits: hits.slice(0, limit), related: related.slice(0, 8) };
}

export interface Segment { text: string; mark: boolean }

/** Split text into segments, marking the words that matched. */
export function markWords(text: string, matched: Set<string>): Segment[] {
  const parts = text.split(/(\s+)/);
  const out: Segment[] = [];
  for (const part of parts) {
    const mark = !!part.trim() && tokens(part).some((t) => matched.has(t));
    const last = out[out.length - 1];
    if (last && last.mark === mark) last.text += part;
    else out.push({ text: part, mark });
  }
  return out;
}

/** About `words` words of text around the first matched word, with … where it was cut. */
export function snippet(text: string, matched: Set<string>, words = 26): Segment[] {
  const parts = text.split(/\s+/).filter(Boolean);
  if (!parts.length) return [];
  const first = parts.findIndex((w) => tokens(w).some((t) => matched.has(t)));
  const start = Math.max(0, (first < 0 ? 0 : first) - 8);
  const end = Math.min(parts.length, start + words);
  const body = parts.slice(start, end).join(' ');
  return markWords(`${start > 0 ? '… ' : ''}${body}${end < parts.length ? ' …' : ''}`, matched);
}
