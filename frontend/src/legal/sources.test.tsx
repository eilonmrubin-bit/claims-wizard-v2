/** Legal sources map: every section's "?" links to the guide, every industry is a real one. */
import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { LEGAL_TOPICS, sourcesFor } from './sources';
import type { LegalTopicId } from './sources';
import { LEGAL_TEXT, parseLegalText } from './legalText';
import { legalSourceHelp } from './legalHelp';
import { GUIDE_CHAPTERS } from '../guide/guideContent';
import { guideAnchor } from '../guide/anchors';

const settings = JSON.parse(readFileSync(resolve(__dirname, '../../../backend/settings.json'), 'utf8'));
const industries = new Set(Object.keys(settings.severance_config.industries));
const topics = Object.keys(LEGAL_TOPICS) as LegalTopicId[];

describe('legal sources', () => {
  it('the topics of LEGAL_TEXT.md with rules are the results sections, and none is missing', () => {
    const withRules = Object.entries(LEGAL_TEXT.topics)
      .filter(([, t]) => t.general.length || t.byIndustry).map(([id]) => id);
    expect(new Set(withRules)).toEqual(new Set(topics));
  });

  it('a broken legal-text file is refused, not shown with a gap', () => {
    expect(() => parseLegalText('# נושא: x | y\n\n## כללים: כללי\n\n- [a] כלל\n  מקור: {law.nope}')).toThrow('law.nope');
    expect(() => parseLegalText('# נושא: x | y\n\n## כותרת אחרת')).toThrow('unknown heading');
  });

  it('the guide holds the "legal-sources" topic', () => {
    const markup = renderToStaticMarkup(
      <>{GUIDE_CHAPTERS.map((c) => <section key={c.id} id={guideAnchor(c.id)}>{c.body}</section>)}</>,
    );
    expect(markup).toContain(`id="${guideAnchor('legal-sources')}"`);
  });

  for (const t of topics) {
    it(`${t}: industries exist, every rule has a source`, () => {
      for (const ind of Object.keys(LEGAL_TOPICS[t].byIndustry ?? {})) expect(industries.has(ind), ind).toBe(true);
      for (const ind of [undefined, ...industries]) {
        const items = sourcesFor(t, ind);
        expect(new Set(items.map((s) => s.key)).size).toBe(items.length);
        for (const s of items) {
          expect(s.rule.trim(), `${t}/${ind}/${s.key}`).not.toBe('');
          expect(s.source.trim(), `${t}/${ind}/${s.key}`).not.toBe('');
        }
        const help = legalSourceHelp(t, ind);
        if (items.length) expect(help?.guide).toBe('legal-sources');
        else expect(help).toBeNull();
      }
    });
  }

  it('an industry entry replaces the general rule with the same key', () => {
    const cleaning = sourcesFor('pension', 'cleaning');
    expect(cleaning.every((s) => s.source.includes('הניקיון'))).toBe(true);
    expect(cleaning.filter((s) => s.key === 'rate')).toHaveLength(1);
    expect(sourcesFor('pension', 'general')[0].source).toContain('ביטוח פנסיוני');
  });

  it('construction severance contributions come from the construction order', () => {
    const req = sourcesFor('severance', 'construction').filter((s) => s.key === 'required');
    expect(req).toHaveLength(1);
    expect(req[0].rule).toContain('8.33%');
  });

  it('no אש"ל rules outside construction', () => {
    expect(sourcesFor('meal_allowance', 'general')).toEqual([]);
  });
});
