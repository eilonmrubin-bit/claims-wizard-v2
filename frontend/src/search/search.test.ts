import { describe, expect, it } from 'vitest';
import { fieldHelp } from '../helpTexts';
import { normalize, variants } from './normalize';
import { prepare, search } from './engine';
import { FIELD_SECTION_KEYS, staticEntries } from './staticIndex';

const index = prepare(staticEntries());
const top = (q: string, n = 5) => search(index, q).hits.slice(0, n).map((h) => h.entry.title);

describe('normalize', () => {
  it('folds quote marks, final letters and niqqud', () => {
    expect(normalize('אש"ל')).toBe(normalize('אש״ל'));
    expect(normalize('אשל')).toBe(normalize('אש״ל'));
    expect(normalize('שָׁלוֹם')).toBe('שלומ');
  });
  it('strips prefixes and plural endings', () => {
    expect(variants(normalize('והחגים'))).toContain('חג');
    expect(variants('בשבת')).toContain('שבת');
  });
});

describe('search', () => {
  it('every field "?" says where it is', () => {
    for (const k of Object.keys(fieldHelp)) expect(FIELD_SECTION_KEYS, k).toContain(k);
  });

  it('finds the rest-day field by its name', () => {
    expect(top('יום מנוחה')).toContain('יום מנוחה');
  });

  it('finds the rest-day field by a similar term', () => {
    const r = search(index, 'שבת');
    expect(r.hits.slice(0, 8).map((h) => h.entry.title)).toContain('יום מנוחה');
    expect(r.related).toContain('יום מנוחה');
  });

  it('finds while typing (start of a word)', () => {
    expect(top('התיישנ')).toContain('התיישנות');
  });

  it('tolerates a small typo', () => {
    expect(top('התישנות', 8)).toContain('התיישנות');
  });

  it('ignores question words', () => {
    expect(top('איפה מזינים את המחוז', 8)).toContain('מחוז');
  });

  it('finds a right by a synonym', () => {
    expect(top('משכורת', 8)).toContain('מדרגות שכר');
    expect(top('פיטורים', 8)).toContain('פיצויי פיטורין');
  });

  it('finds lodging with or without quote marks', () => {
    expect(top('אשל', 8)).toContain('אש״ל');
  });

  it('returns nothing for gibberish', () => {
    expect(search(index, 'קקקקקקק').hits).toHaveLength(0);
  });
});

describe('guide links', () => {
  it('every guide link of the index exists in the guide', () => {
    const ids = new Set(staticEntries().filter((e) => e.group === 'guide').map((e) => e.guide));
    for (const e of staticEntries()) if (e.guide) expect(ids.has(e.guide), `${e.id} → ${e.guide}`).toBe(true);
  });
});
