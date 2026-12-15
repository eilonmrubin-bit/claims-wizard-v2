import type { ReactNode } from 'react';
import { Topic } from '../../guide/Topic';
import { LEGAL_TOPICS } from '../sources';
import type { LegalSource, LegalTopicId } from '../sources';
import { CASE_LAW, backgroundChapterId } from './topics';

/** Industry names, as in the form's industry field. */
const INDUSTRY_LABELS: Record<string, string> = {
  construction: 'בנייה',
  cleaning: 'ניקיון',
  agriculture: 'חקלאות',
  gardening: 'גננות ונוי',
  metal: 'מתכת, חשמל ואלקטרוניקה',
  wood: 'עץ (עד 20 עובדים)',
  wood_large: 'עץ (מעל 20 עובדים)',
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
 * One topic of the normative background: the case-law summary (when there is one), then the
 * rules the calculation applies and their sources, general and by industry (sources.ts).
 * No tables: sources are never shown inside tables (user, 13.12.2026).
 * Plain JSX, not a component: the Ctrl+F search reads the guide's text and topics without rendering.
 */
export function backgroundBody(topic: LegalTopicId): ReactNode {
  const t = LEGAL_TOPICS[topic];
  const id = backgroundChapterId(topic);
  const sections = CASE_LAW[topic] ?? [];
  const industries = Object.entries(t.byIndustry ?? {}).filter(([, v]) => v.length > 0);
  return (
    <>
      {sections.length > 0 && <p className="bg-kind">סיכום הפסיקה</p>}
      {sections.map((s) => (
        <Topic key={s.id} id={`${id}-${s.id}`} title={s.title}>{s.body}</Topic>
      ))}
      {(t.general.length > 0 || industries.length > 0) && (
        <Topic id={`${id}-rules`} title="הכללים שהתוכנה מחילה ומקורותיהם">
          <div className="bg-rules-box">
          {t.general.length > 0 && ruleList(t.general)}
          {t.general.length > 0 && industries.length > 0 && (
            <p>בענפים שלהלן חלים כללים משלהם, במקום הכלל הכללי באותו עניין או בנוסף לו.</p>
          )}
          {industries.map(([ind, items]) => (
            <div key={ind} className="bg-industry">
              <h4>בענף {INDUSTRY_LABELS[ind] ?? ind}</h4>
              {ruleList(items)}
            </div>
          ))}
          </div>
        </Topic>
      )}
    </>
  );
}
