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
      ? 'תקופת העבודה כולה בתוך תקופת ההתיישנות (7 שנים בתוספת ימי ההקפאה)'
      : 'תקופת העבודה כולה בתוך 7 השנים שלפני הגשת התביעה';
  }
  return 'לא נמצאו סכומים בתקופה שהתיישנה';
}

/** Calculation reasons without a dash: "ענף כללי — אין חובה" → "ענף כללי. אין חובה" */
export const plainReason = (reason: string) => reason.replace(/\s+—\s+/g, '. ');
