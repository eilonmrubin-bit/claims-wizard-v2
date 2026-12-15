/**
 * Content of the guide page: chapters in index order, grouped (chapters/types.ts GUIDE_GROUPS).
 * Chapter bodies: chapters/*.tsx. Topics inside a chapter (<Topic>) are the targets of the "?" help tips.
 * Link to the "נתוני יסוד" part with <RefLink to="hours">…</RefLink>
 * (keys: hours, overtime, rights, limitation, current).
 * Every label quoted in the guide must match the screen text in the UI code.
 */
import { TermsChapter } from './terms';
import { START_CHAPTERS } from './chapters/startChapters';
import { FORM_CHAPTERS } from './chapters/formChapters';
import { RESULTS_CHAPTERS } from './chapters/resultsChapters';
import { APP_CHAPTERS } from './chapters/appChapters';
import type { GuideChapter } from './chapters/types';
import { LEGAL_TOPICS } from '../legal/sources';
import { BACKGROUND_GROUP, BACKGROUND_TOPICS, CASE_LAW, backgroundChapterId, backgroundSection } from '../legal/background/topics';
import { backgroundBody } from '../legal/background/chapterBody';

/** The normative background library: one chapter per claim component (legal/background). */
const BACKGROUND_CHAPTERS: GuideChapter[] = BACKGROUND_TOPICS.map((t) => ({
  id: backgroundChapterId(t),
  title: LEGAL_TOPICS[t].title,
  group: BACKGROUND_GROUP,
  section: backgroundSection(t),
  caseLaw: !!CASE_LAW[t],
  body: backgroundBody(t),
}));

export const GUIDE_CHAPTERS: GuideChapter[] = [
  ...START_CHAPTERS,
  ...FORM_CHAPTERS,
  ...RESULTS_CHAPTERS,
  ...APP_CHAPTERS,
  ...BACKGROUND_CHAPTERS,
  { id: 'terms', title: 'מונחים', group: 'מונחים ונתוני יסוד', body: <TermsChapter /> },
];
