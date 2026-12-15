/** The normative background library (user, 15.12.2026). */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { GUIDE_CHAPTERS } from '../../guide/guideContent';
import { guideAnchor } from '../../guide/anchors';
import { fieldHelp, sectionHelp } from '../../helpTexts';
import { LEGAL_TOPICS } from '../sources';
import type { LegalTopicId } from '../sources';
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

describe('library sections', () => {
  it('every topic is in a named section, once', async () => {
    const { BACKGROUND_SECTIONS } = await import('./topics');
    const all = BACKGROUND_SECTIONS.flatMap((s) => s.topics);
    expect(new Set(all).size).toBe(all.length);
    expect(new Set(all)).toEqual(new Set(Object.keys(LEGAL_TOPICS)));
  });
});
