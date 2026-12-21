/**
 * The normative background library ("מקור נורמטיבי", formerly "רקע נורמטיבי", user 15.12.2026; sub-tabs per subject, user
 * 21.12.2026): one guide chapter per claim component, grouped into sub-tabs (BACKGROUND_SECTIONS).
 * Each chapter holds the case-law summary of the topic (when there is one) and the rules and
 * sources of the central map (sources.ts).
 *
 * Adding background to a topic: write its sections in a file of its own here and list it in
 * CASE_LAW. A new claim component gets a chapter by itself once it is in LEGAL_TOPICS; a subject
 * with case law but no results section (wage delay, proof) is listed in EXTRA_TOPICS.
 */
import { guideAnchor } from '../../guide/anchors';
import { openGuide } from '../../guide/navigation';
import { LEGAL_TOPICS } from '../sources';
import type { LegalTopicId } from '../sources';
import type { BackgroundSection } from './types';
import { NET_GROSS_BACKGROUND } from './netGross';
import {
  SALARY_BACKGROUND, OVERTIME_BACKGROUND, HOLIDAYS_BACKGROUND, VACATION_BACKGROUND, RECREATION_BACKGROUND,
} from './wageRights';
import { PENSION_BACKGROUND, SEVERANCE_BACKGROUND } from './endOfWork';
import {
  TRAVEL_BACKGROUND, SENIORITY_BONUS_BACKGROUND, LIMITATION_BACKGROUND, WAGE_DELAY_BACKGROUND, PROOF_BACKGROUND,
} from './otherTopics';

export const BACKGROUND_GROUP = 'מקור נורמטיבי' as const;

/** Subjects of the library that are not a results section (no entry in LEGAL_TOPICS). */
export const EXTRA_TOPICS = {
  wage_delay: 'הלנת שכר',
  proof: 'נטל ההוכחה ותלושי שכר',
} as const;
export type BackgroundTopicId = LegalTopicId | keyof typeof EXTRA_TOPICS;

export const backgroundTitle = (t: BackgroundTopicId) =>
  t in EXTRA_TOPICS ? EXTRA_TOPICS[t as keyof typeof EXTRA_TOPICS] : LEGAL_TOPICS[t as LegalTopicId].title;

/** Case-law summaries by topic. */
export const CASE_LAW: Partial<Record<BackgroundTopicId, BackgroundSection[]>> = {
  net_gross: NET_GROSS_BACKGROUND,
  salary: SALARY_BACKGROUND,
  overtime: OVERTIME_BACKGROUND,
  holidays: HOLIDAYS_BACKGROUND,
  vacation: VACATION_BACKGROUND,
  recreation: RECREATION_BACKGROUND,
  pension: PENSION_BACKGROUND,
  severance: SEVERANCE_BACKGROUND,
  travel: TRAVEL_BACKGROUND,
  seniority_bonus: SENIORITY_BONUS_BACKGROUND,
  limitation: LIMITATION_BACKGROUND,
  wage_delay: WAGE_DELAY_BACKGROUND,
  proof: PROOF_BACKGROUND,
};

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
  { title: 'נסיעות ואש"ל', topics: ['travel', 'meal_allowance'] },
  { title: 'תוספות ענפיות', topics: ['seniority_bonus', 'annual_grant', 'meal_money', 'family_allowance'] },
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
