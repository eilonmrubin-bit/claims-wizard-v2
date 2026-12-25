import React from 'react';
import { Alert } from 'antd';
import { formatDate } from './format';
import { oldSeparateJobs, type ClaimInput } from './claimWarnings';

interface Normalization { rule: string; entered?: unknown; used?: unknown }

/** What the calculation did with the input, or what to check in it before filing (user, 25.12.2026) */
export const ResultNotices: React.FC<{
  input?: ClaimInput;
  normalizations?: Normalization[];
  filingDate?: string | null;
  severanceClaimed: boolean;
}> = ({ input, normalizations = [], filingDate, severanceClaimed }) => {
  const future = normalizations.find(n => n.rule === 'future_end');
  const old = severanceClaimed ? oldSeparateJobs(input, filingDate) : [];
  const texts = [
    ...(future ? [`תאריך סיום העבודה שהוזן, ${formatDate(String(future.entered))}, עוד לא הגיע. כל הזכויות חושבו עד ${formatDate(String(future.used))}.`] : []),
    ...old.map(end => `אחת מתקופות העבודה הסתיימה ב-${formatDate(end)}, יותר מ-7 שנים לפני ההגשה, והייתה אחריה הפסקה של יותר מחצי שנה. `
      + 'פיצויי הפיטורים עליה נכללים בסכום התביעה. כדאי לבדוק לפני ההגשה אם לתבוע אותם.'),
  ];
  return <>{texts.map(t => <Alert key={t} type="warning" showIcon style={{ marginBottom: 24 }} message={t} />)}</>;
};
