/**
 * The normative background library ("מקור נורמטיבי", formerly "רקע נורמטיבי", user 15.12.2026; sub-tabs per subject, user
 * 21.12.2026): one guide chapter per claim component, grouped into sub-tabs (BACKGROUND_SECTIONS).
 * Each chapter holds the case-law summary of the topic (when there is one) and its rules and
 * sources, all read from docs/legal/LEGAL_TEXT.md.
 *
 * Adding background to a topic: write a "פסיקה" part under the topic in that file. A subject with
 * case law but no results section (wage delay, proof) is also listed in EXTRA_TOPICS.
 */
import { guideAnchor } from '../../guide/anchors';
import { openGuide } from '../../guide/navigation';
import { LEGAL_TOPICS } from '../sources';
import type { LegalTopicId } from '../sources';
import type { BackgroundSection } from './types';
import { caseLawOf } from './caseLaw';
import { LEGAL_TEXT } from '../legalText';

export const BACKGROUND_GROUP = 'מקור נורמטיבי' as const;

/** Subjects of the library that are not a results section (no entry in LEGAL_TOPICS). */
export const EXTRA_TOPICS = ['wage_delay', 'proof'] as const;
export type BackgroundTopicId = LegalTopicId | (typeof EXTRA_TOPICS)[number];

export const backgroundTitle = (t: BackgroundTopicId) => LEGAL_TEXT.topics[t].title;

/** Case-law summaries by topic. */
export const CASE_LAW: Partial<Record<BackgroundTopicId, BackgroundSection[]>> = Object.fromEntries(
  Object.keys(LEGAL_TEXT.caseLaw).map((t) => [t, caseLawOf(t)]),
);

/**
 * The library's sub-tabs (user, 21.12.2026): one tab per subject of the claim, short labels;
 * related claim components share a tab.
 */
export const BACKGROUND_SECTIONS: { title: string; topics: BackgroundTopicId[] }[] = [
  { title: 'שכר', topics: ['net_gross', 'salary', 'job_scope'] },
  { title: 'שעות נוספות', topics: ['overtime'] },
  { title: 'חגים', topics: ['holidays'] },
  { title: 'חופשה', topics: ['vacation'] },
  { title: 'הבראה', topics: ['recreation'] },
  { title: 'פנסיה וקרן השתלמות', topics: ['pension', 'training_fund'] },
  { title: 'סיום העבודה', topics: ['severance'] },
  { title: 'נסיעות ואש"ל', topics: ['travel', 'meal_allowance', 'daily_meals', 'travel_time'] },
  { title: 'תוספות ענפיות', topics: ['shift_supplement', 'seniority_bonus', 'annual_grant', 'meal_money', 'family_allowance'] },
  { title: 'הלנה והתיישנות', topics: ['wage_delay', 'limitation'] },
  { title: 'הוכחה', topics: ['proof'] },
];

/** A topic of the map that no section lists yet goes to a last section, so none is lost. */
const OTHER = 'נושאים נוספים';
const listed = new Set(BACKGROUND_SECTIONS.flatMap((s) => s.topics));
const unlisted = (Object.keys(LEGAL_TOPICS) as LegalTopicId[]).filter((t) => !listed.has(t));
const SECTIONS = unlisted.length ? [...BACKGROUND_SECTIONS, { title: OTHER, topics: unlisted }] : BACKGROUND_SECTIONS;

/** Chapter order: by section. */
export const BACKGROUND_TOPICS: BackgroundTopicId[] = SECTIONS.flatMap((s) => s.topics);

/** The section a topic is in (its sub-tab). */
export const backgroundSection = (topic: BackgroundTopicId) => SECTIONS.find((s) => s.topics.includes(topic))!.title;

/** Chapter id of a topic (the guide anchor is guideAnchor(id)). */
export const backgroundChapterId = (topic: BackgroundTopicId) => `bg-${topic}`;
export const backgroundAnchor = (topic: BackgroundTopicId) => guideAnchor(backgroundChapterId(topic));

/** Opens the library at its first topic (the "מקור נורמטיבי" tab of the guide). */
export function openBackground() {
  openGuide({ target: backgroundAnchor(BACKGROUND_TOPICS[0]) });
}
