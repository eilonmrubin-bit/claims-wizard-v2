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

/** Chapter order: topics with a case-law summary first, then the map's order. */
export const BACKGROUND_TOPICS: LegalTopicId[] = (() => {
  const all = Object.keys(LEGAL_TOPICS) as LegalTopicId[];
  return [...all.filter((t) => CASE_LAW[t]), ...all.filter((t) => !CASE_LAW[t])];
})();

/** Chapter id of a topic (the guide anchor is guideAnchor(id)). */
export const backgroundChapterId = (topic: LegalTopicId) => `bg-${topic}`;
export const backgroundAnchor = (topic: LegalTopicId) => guideAnchor(backgroundChapterId(topic));

/** Opens the library at its first topic (toolbar, home screen). */
export function openBackground() {
  openGuide({ target: backgroundAnchor(BACKGROUND_TOPICS[0]) });
}
