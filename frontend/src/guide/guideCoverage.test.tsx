/** Every "?" help tip links to the guide, and the guide holds that topic. */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { fieldHelp, legalReviewHelp, sectionHelp } from '../helpTexts';
import { GUIDE_CHAPTERS } from './guideContent';
import { guideAnchor } from './anchors';
import { FORM_SECTIONS } from '../app/constants';

const markup = renderToStaticMarkup(
  <>{GUIDE_CHAPTERS.map((c) => <section key={c.id} id={guideAnchor(c.id)}>{c.body}</section>)}</>,
);
const ids = new Set(Array.from(markup.matchAll(/ id="([^"]+)"/g), (m) => m[1]));

describe('guide covers the help tips', () => {
  const tips = { ...sectionHelp, ...fieldHelp, legal_review: legalReviewHelp };
  for (const [key, help] of Object.entries(tips)) {
    it(`${key} → guide`, () => {
      expect(help.guide, `${key} has no guide link`).toBeTruthy();
      expect(ids.has(guideAnchor(help.guide!)), `guide has no "${help.guide}"`).toBe(true);
    });
  }

  it('every form step has a help tip', () => {
    for (const s of FORM_SECTIONS) expect(sectionHelp[s.key], s.key).toBeTruthy();
  });

  it('guide ids are unique', () => {
    const all = Array.from(markup.matchAll(/ id="([^"]+)"/g), (m) => m[1]);
    expect(all.length).toBe(new Set(all).size);
  });
});
