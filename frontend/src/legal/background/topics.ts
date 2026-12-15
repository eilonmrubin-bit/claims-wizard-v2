/**
 * The normative background library ("רקע נורמטיבי", user 15.12.2026): one guide chapter per
 * claim component, in the guide group "רקע נורמטיבי". Each chapter holds the case-law summary
 * of the topic (when there is one) and the rules and sources of the central map (sources.ts).
 *
 * Adding background to a topic: write its sections in a file of its own here and list it in
 * CASE_LAW. A new claim component gets a chapter by itself once it is in LEGAL_TOPICS.
 */
import { guideAnchor } from '../../guide/anchors';
import { openGuide } from '../../guide/navigation';
import { LEGAL_TOPICS } from '../sources';
import type { LegalTopicId } from '../sources';
import type { BackgroundSection } from './types';
import { NET_GROSS_BACKGROUND } from './netGross';

export const BACKGROUND_GROUP = 'רקע נורמטיבי' as const;

/** Case-law summaries by topic. */
export const CASE_LAW: Partial<Record<LegalTopicId, BackgroundSection[]>> = {
  net_gross: NET_GROSS_BACKGROUND,
};

/**
 * The library's sections (user, 15.12.2026: topics easy to tell apart): related claim components
 * together, each section with its heading in the library's index.
 */
export const BACKGROUND_SECTIONS: { title: string; topics: LegalTopicId[] }[] = [
  { title: 'שכר והיקף משרה', topics: ['net_gross', 'salary', 'job_scope'] },
  { title: 'שעות עבודה, מנוחה וחגים', topics: ['overtime', 'holidays'] },
  { title: 'חופשה והבראה', topics: ['vacation', 'recreation'] },
  { title: 'הפרשות לפנסיה ולקרן השתלמות', topics: ['pension', 'training_fund'] },
  { title: 'סיום העסקה', topics: ['severance'] },
  { title: 'החזר הוצאות ותוספות ענפיות', topics: ['travel', 'meal_allowance', 'seniority_bonus', 'annual_grant', 'meal_money', 'family_allowance'] },
  { title: 'התיישנות', topics: ['limitation'] },
];

/** A topic of the map that no section lists yet goes to a last section, so none is lost. */
const OTHER = 'נושאים נוספים';
const listed = new Set(BACKGROUND_SECTIONS.flatMap((s) => s.topics));
const unlisted = (Object.keys(LEGAL_TOPICS) as LegalTopicId[]).filter((t) => !listed.has(t));
const SECTIONS = unlisted.length ? [...BACKGROUND_SECTIONS, { title: OTHER, topics: unlisted }] : BACKGROUND_SECTIONS;

/** Chapter order: by section. */
export const BACKGROUND_TOPICS: LegalTopicId[] = SECTIONS.flatMap((s) => s.topics);

/** The section a topic is in (its heading in the library's index). */
export const backgroundSection = (topic: LegalTopicId) => SECTIONS.find((s) => s.topics.includes(topic))!.title;

/** Chapter id of a topic (the guide anchor is guideAnchor(id)). */
export const backgroundChapterId = (topic: LegalTopicId) => `bg-${topic}`;
export const backgroundAnchor = (topic: LegalTopicId) => guideAnchor(backgroundChapterId(topic));

/** Opens the library at its first topic (toolbar, home screen). */
export function openBackground() {
  openGuide({ target: backgroundAnchor(BACKGROUND_TOPICS[0]) });
}
