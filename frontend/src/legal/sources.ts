/**
 * Legal sources for every legal rule the results screen applies, read from docs/legal/LEGAL_TEXT.md
 * (legalText.ts). The results screen shows them in the "?" next to each section's title
 * (legal/LegalSourceTip.tsx), and the guide in "מקור נורמטיבי".
 *
 * Adding a rule or an industry: write it in LEGAL_TEXT.md, under its topic. An industry entry with
 * the same key as a general entry replaces it; a new key is added after the general ones.
 */
import { LEGAL_TEXT } from './legalText';
import type { LegalSource, LegalTopic } from './legalText';

export type { LegalSource, LegalTopic } from './legalText';

/** The results sections: each is a topic of the file (sources.test.tsx checks both ways). */
const TOPIC_IDS = [
  'limitation', 'salary', 'net_gross', 'job_scope', 'overtime', 'holidays', 'severance', 'recreation', 'vacation',
  'pension', 'training_fund', 'travel', 'seniority_bonus', 'annual_grant', 'meal_money', 'family_allowance',
  'meal_allowance', 'daily_meals', 'travel_time', 'shift_supplement',
] as const;

export type LegalTopicId = (typeof TOPIC_IDS)[number];
export const LEGAL_TOPICS = Object.fromEntries(
  TOPIC_IDS.map((t) => [t, LEGAL_TEXT.topics[t]]),
) as Record<LegalTopicId, LegalTopic>;

/** The topic's sources for an industry: industry entries replace general entries with the same key. */
export function sourcesFor(topic: LegalTopicId, industry?: string): LegalSource[] {
  const t: LegalTopic = LEGAL_TOPICS[topic];
  const extra = (industry && t.byIndustry?.[industry]) || [];
  const replaced = new Set(extra.map((s) => s.key));
  return [...t.general.filter((s) => !replaced.has(s.key)), ...extra];
}
