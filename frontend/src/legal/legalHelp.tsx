import { createContext } from 'react';
import type { HelpContent } from '../components/Help';
import { LEGAL_TOPICS, sourcesFor } from './sources';
import type { LegalTopicId } from './sources';

/** The case's industry, for the industry's own extension order (set once by ResultsView). */
export const LegalIndustryContext = createContext<string | undefined>(undefined);

/** The help content of a results section's legal sources: one rule per line, its source under it. */
export function legalSourceHelp(topic: LegalTopicId, industry?: string): HelpContent | null {
  const items = sourcesFor(topic, industry);
  if (!items.length) return null;
  return {
    guide: 'legal-sources',
    background: topic,
    title: `מקור משפטי — ${LEGAL_TOPICS[topic].title}`,
    body: (
      <ul className="help-options legal-sources">
        {items.map((s) => (
          <li key={s.key}>
            {s.rule}
            <div className="legal-source">{s.source}</div>
          </li>
        ))}
      </ul>
    ),
  };
}
