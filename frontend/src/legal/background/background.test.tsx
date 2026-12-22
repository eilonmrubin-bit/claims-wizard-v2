/** The normative background library (user, 15.12.2026). */
import { describe, expect, it } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { renderToStaticMarkup } from 'react-dom/server';
import { GUIDE_CHAPTERS } from '../../guide/guideContent';
import { guideAnchor } from '../../guide/anchors';
import { fieldHelp, sectionHelp } from '../../helpTexts';
import { LEGAL_TOPICS } from '../sources';
import type { LegalTopicId } from '../sources';
import { LEGAL_TEXT } from '../legalText';
import { legalSourceHelp } from '../legalHelp';
import { BACKGROUND_GROUP, backgroundChapterId } from './topics';

const chapter = (t: LegalTopicId) => GUIDE_CHAPTERS.find((c) => c.id === backgroundChapterId(t));
const markup = renderToStaticMarkup(
  <>{GUIDE_CHAPTERS.map((c) => <section key={c.id} id={guideAnchor(c.id)}>{c.body}</section>)}</>,
);

describe('normative background', () => {
  it('every topic of the legal-source map has a chapter in the library', () => {
    for (const t of Object.keys(LEGAL_TOPICS) as LegalTopicId[]) {
      expect(chapter(t)?.group, t).toBe(BACKGROUND_GROUP);
    }
  });

  it('net-to-gross holds the case-law summary that was in the claim', () => {
    const html = renderToStaticMarkup(<>{chapter('net_gross')!.body}</>);
    for (const ruling of ['3393-02-17', '47662-06-25', '272/06', '1631/08', 'רטנר', '597-03-19', '27940-03-20',
      'WOLDEGERGIS', '14226-10-19', 'תקנה 3(א)']) {
      expect(html, ruling).toContain(ruling);
    }
  });

  it('no legal sources inside tables (user, 13.12.2026)', () => {
    for (const c of GUIDE_CHAPTERS.filter((x) => x.group === BACKGROUND_GROUP)) {
      expect(renderToStaticMarkup(<>{c.body}</>), c.id).not.toContain('<table');
    }
  });

  it('every link to the library has its chapter', () => {
    const ids = new Set(Array.from(markup.matchAll(/ id="([^"]+)"/g), (m) => m[1]));
    const tips = [...Object.values({ ...sectionHelp, ...fieldHelp }),
      ...(Object.keys(LEGAL_TOPICS) as LegalTopicId[]).map((t) => legalSourceHelp(t))];
    for (const h of tips) {
      if (h?.background) expect(ids.has(guideAnchor(`bg-${h.background}`)), h.background).toBe(true);
    }
  });
});

describe('results cards', () => {
  it('every card with a legal-source "?" also shows the "מקור נורמטיבי" link of the same topic (user, 22.12.2026)', () => {
    const dir = resolve(__dirname, '../../results');
    const topicsOf = (src: string, tag: string) =>
      Array.from(src.matchAll(new RegExp(`<${tag} topic=("[^"]+"|\\{[^}]+\\})`, 'g')), (m) => m[1]).sort();
    let cards = 0;
    for (const f of readdirSync(dir, { recursive: true, encoding: 'utf8' }).filter((x) => x.endsWith('.tsx'))) {
      const src = readFileSync(resolve(dir, f), 'utf8');
      const tips = topicsOf(src, 'LegalSourceTip');
      expect(topicsOf(src, 'BackgroundLink'), f).toEqual(tips);
      cards += tips.length;
    }
    expect(cards).toBeGreaterThan(0);
  });
});

describe('library sections', () => {
  it('every topic is in a named section, once', async () => {
    const { BACKGROUND_SECTIONS } = await import('./topics');
    const all = BACKGROUND_SECTIONS.flatMap((s) => s.topics);
    expect(new Set(all).size).toBe(all.length);
    const { EXTRA_TOPICS } = await import('./topics');
    expect(new Set(all)).toEqual(new Set([...Object.keys(LEGAL_TOPICS), ...EXTRA_TOPICS]));
  });

  it('every subject of the claim has case law or sources in its tab (user, 21.12.2026)', async () => {
    const { BACKGROUND_SECTIONS, CASE_LAW } = await import('./topics');
    for (const s of BACKGROUND_SECTIONS) {
      expect(s.topics.some((t) => (CASE_LAW[t]?.length ?? 0) > 0), s.title).toBe(true);
    }
  });

  it('the rulings checked while the skills were built are in the library', () => {
    const html = markup;
    for (const ruling of ['547/06', '300175/97', '38313-03-18', '122/03', '25181-03-19', '52022-11-24',
      '26706-05-11', '1697-07-12', '11521-02-22', '731/07', '402/07', '43694-12-11', '26ב', '20880-07-20', '10940-10-15']) {
      expect(html, ruling).toContain(ruling);
    }
  });

  it('every ruling in the citation list is cited somewhere', () => {
    const file = readFileSync(resolve(__dirname, '../../../../docs/legal/LEGAL_TEXT.md'), 'utf8');
    for (const k of Object.keys(LEGAL_TEXT.names).filter((x) => x.startsWith('case.'))) expect(file, k).toContain(`{${k}}`);
  });

  it('no file mark is left in the text the guide shows', () => {
    for (const mark of ['{case.', '{law.', '{order.', '[מקור', '**']) expect(markup, mark).not.toContain(mark);
  });
});
