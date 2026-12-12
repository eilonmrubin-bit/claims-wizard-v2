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
import { DOCUMENTS_CHAPTER } from './chapters/documentsChapter';
import { APP_CHAPTERS } from './chapters/appChapters';
import type { GuideChapter } from './chapters/types';

export const GUIDE_CHAPTERS: GuideChapter[] = [
  ...START_CHAPTERS,
  ...FORM_CHAPTERS,
  DOCUMENTS_CHAPTER,
  ...RESULTS_CHAPTERS,
  ...APP_CHAPTERS,
  { id: 'terms', title: 'מונחים', group: 'מונחים ונתוני יסוד', body: <TermsChapter /> },
];
