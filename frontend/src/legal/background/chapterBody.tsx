import type { ReactNode } from 'react';
import { Topic } from '../../guide/Topic';
import { LEGAL_TOPICS } from '../sources';
import type { LegalSource, LegalTopicId } from '../sources';
import { CASE_LAW, backgroundChapterId } from './topics';
import type { BackgroundTopicId } from './topics';

/** Industry names, as in the form's industry field. */
const INDUSTRY_LABELS: Record<string, string> = {
  construction: 'בנייה',
  cleaning: 'ניקיון',
  agriculture: 'חקלאות',
  gardening: 'גננות ונוי',
  metal: 'מתכת, חשמל ואלקטרוניקה',
  wood: 'עץ (עד 20 עובדים)',
  wood_large: 'עץ (מעל 20 עובדים)',
  metal_large: 'מתכת (מעל 20 עובדים)',
  garages: 'מוסכים',
  halls: 'אולמות וגני אירועים',
};

const ruleList = (items: LegalSource[]) => (
  <ul className="bg-rules">
    {items.map((s) => (
      <li key={s.key}>
        {s.rule}
        <div className="legal-source">{s.source}</div>
      </li>
    ))}
  </ul>
);

/**
 * One topic of the normative background: two main headings, "פסיקה" (the case-law summary, when
 * there is one) and "כללים ומקורות" (sources.ts, general and by industry), each holding only sub-headings
 * (user, 16.12.2026: one main heading with sub-headings inside, headings as short as possible).
 * No tables: sources are never shown inside tables (user, 13.12.2026).
 * Plain JSX, not a component: the Ctrl+F search reads the guide's text and topics without rendering.
 */
export function backgroundBody(topic: BackgroundTopicId): ReactNode {
  // A subject with no results section (wage delay, proof) has case law only
  const t = LEGAL_TOPICS[topic as LegalTopicId] ?? { title: '', general: [] };
  const id = backgroundChapterId(topic);
  const sections = CASE_LAW[topic] ?? [];
  const industries = Object.entries(t.byIndustry ?? {}).filter(([, v]) => v.length > 0);
  return (
    <>
      {sections.length > 0 && (
        <Topic id={`${id}-case-law`} title="פסיקה">
          {sections.map((s) => (
            <Topic key={s.id} id={`${id}-${s.id}`} title={s.title} sub>{s.gist && <p className="bg-gist">{s.gist}</p>}{s.body}</Topic>
          ))}
        </Topic>
      )}
      {(t.general.length > 0 || industries.length > 0) && (
        <Topic id={`${id}-rules`} title="כללים ומקורות">
          {t.general.length > 0 && (
            <Topic id={`${id}-rules-general`} title="כללי" sub>
              <div className="bg-rules-box">{ruleList(t.general)}</div>
            </Topic>
          )}
          {industries.map(([ind, items]) => (
            <Topic key={ind} id={`${id}-rules-${ind}`} title={INDUSTRY_LABELS[ind] ?? ind} sub>
              <div className="bg-rules-box">
                {t.general.length > 0 && <p>במקום הכלל הכללי באותו עניין או בנוסף לו:</p>}
                {ruleList(items)}
              </div>
            </Topic>
          ))}
        </Topic>
      )}
    </>
  );
}
