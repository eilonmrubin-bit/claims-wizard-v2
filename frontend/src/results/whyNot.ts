/**
 * Short reasons for what the results screen leaves out (user, 9.12: hide empty or
 * immaterial sections, but say why). Reasons come from the calculation, not guessed.
 */
import type { LimitationResults } from './types';

const DAY = (iso?: string) => (iso ? Date.parse(`${iso}T00:00:00Z`) : NaN);

/** "לא חלה התיישנות: ..." when nothing was cut; null when limitation cut something. */
export function limitationReason(limitation: LimitationResults | undefined, excludedTotal: number): string | null {
  if (excludedTotal >= 0.005) return null;
  const general = limitation?.windows?.find((w) => w.type_id === 'general');
  const start = DAY(limitation?.timeline_data?.employment_start);
  const eff = DAY(general?.effective_window_start);
  if (!Number.isNaN(start) && !Number.isNaN(eff) && start >= eff) {
    const frozen = (general?.freeze_periods_applied ?? []).some((f) => f.days > 0);
    return frozen
      ? 'כל תקופת העבודה נמצאת בתוך תקופת ההתיישנות (7 שנים ועוד ימי ההקפאה).'
      : 'כל תקופת העבודה נמצאת בתוך 7 השנים שלפני הגשת התביעה.';
  }
  return 'בתקופה שהתיישנה לא היו סכומים לתביעה.';
}

/** Reasons the calculation gives (the skills fix their wording), shown as full sentences. */
const REASON_TEXT: Record<string, string> = {
  'ענף חקלאות — אין זכות אישית לעובד רגיל': 'בענף החקלאות לעובד רגיל אין זכות אישית לקרן השתלמות.',
  'ענף כללי — אין חובת קרן השתלמות, אלא אם הוזנו מדרגות לפי חוזה אישי':
    'בענף הכללי אין חובה להפריש לקרן השתלמות, אלא אם הוזנו מדרגות לפי חוזה אישי.',
  'הזכות כובתה בטופס (זכויות נתבעות)': 'הזכות כובתה בטופס, בזכויות הנתבעות.',
  'לא השלים את תקופת העבודה המינימלית': 'העובד לא השלים את תקופת העבודה המינימלית.',
  'לא צוינה סיבת סיום העסקה': 'לא נבחרה סיבת סיום העסקה.',
  'תקופת העסקה פחות משנה': 'תקופת ההעסקה קצרה משנה.',
  'אין תקופות העסקה': 'לא הוזנו תקופות העסקה.',
};

/** A calculation reason as a full sentence; unknown reasons lose their dash: "א — ב" → "א. ב." */
export const plainReason = (reason: string) => {
  if (REASON_TEXT[reason]) return REASON_TEXT[reason];
  const text = reason.replace(/\s+—\s+/g, '. ');
  return /[.?!]$/.test(text) ? text : `${text}.`;
};
