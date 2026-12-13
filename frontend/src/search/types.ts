import type { ReactNode } from 'react';
import type { HelpContent } from '../components/Help';

/** Where choosing a search result takes the user. */
export type SearchTarget =
  | { type: 'section'; section: string }
  /** A field by its "?" title or its label text; section null = on the results screen. */
  | { type: 'field'; section: string | null; label: string }
  | { type: 'result'; label: string }
  /** An element id inside the guide (topic, chapter or glossary term). */
  | { type: 'guide'; anchor: string };

/** Result groups, shown in this order unless the screen in view comes first. */
export type SearchGroup = 'form' | 'results' | 'guide';

export interface SearchEntry {
  /** Unique key: kind + location. */
  id: string;
  group: SearchGroup;
  /** The name as it appears on the screen. */
  title: string;
  /** Breadcrumb, e.g. "טופס קלט › הגדרות כלליות". */
  where: string;
  /** Plain text matched and quoted in the snippet. */
  text?: string;
  /** Extra words this entry is found by (glossary aliases). */
  keywords?: string[];
  /** The "?" explanation of the field or step, shown in the preview. */
  help?: HelpContent;
  /** Guide topic or term body, shown in the preview. */
  preview?: ReactNode;
  /** Guide element id for "הסבר מלא במדריך". */
  guide?: string;
  target: SearchTarget;
  /** Ranking factor (steps and fields a little above guide text). */
  boost?: number;
}
