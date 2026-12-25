import type { ShiftData } from '../types';
import type { OtTierData } from '../presentationTypes';
import { countText, formatDate, isoDayOfWeek } from '../format';

/** The month a shift is counted in, 'YYYY-MM' (SSOT assigned_month; older results: its assigned day's) */
export const shiftMonthKey = (sh: ShiftData): string =>
  sh.assigned_month ? `${sh.assigned_month[0]}-${String(sh.assigned_month[1]).padStart(2, '0')}` : sh.assigned_day.slice(0, 7);

/** The day a shift is listed on: its assigned day, or the day it started when that day is outside its month */
export const shiftDay = (sh: ShiftData): string =>
  sh.assigned_day.slice(0, 7) === shiftMonthKey(sh) ? sh.assigned_day : sh.date;

// Helper: format datetime to time only ('YYYY-MM-DDTHH:MM[:SS]', no timezone conversion)
export const formatTime = (datetime: string | undefined): string => {
  if (!datetime) return '-';
  const m = /T(\d{2}):(\d{2})/.exec(datetime);
  return m ? `${m[1]}:${m[2]}` : '-';
};

// Helper: format datetime to date and time
export const formatDateTime = (datetime: string | undefined): string => {
  if (!datetime) return '-';
  return `${formatDate(datetime)} ${formatTime(datetime)}`;
};

// Helper: get tier label. The rate is the row's own: an industry order may raise it
const getTierLabel = (t: Pick<OtTierData, 'tier' | 'in_rest' | 'rate_pct'>): string => {
  const pct = `${Math.round(t.rate_pct)}%`;
  if (t.in_rest) return t.tier === 0 && t.rate_pct > 150 ? `${pct} (מנוחה, שעות רגילות)` : `${pct} (מנוחה)`;
  return t.tier === 0 && t.rate_pct > 100 ? `${pct} (יום שישי)` : pct;
};

// Helper: get claim percentage label (what we actually claim, not the full rate)
export const getClaimLabel = (claimMultiplier: number): string => `${Math.round(claimMultiplier * 100)}%`;

/** The rate of a shift's regular hours in the rest window: 150%, or the industry order's */
export const restRegularPct = (shift: ShiftData): number => {
  const row = shift.pricing_breakdown?.find((b) => b.in_rest && b.tier === 0);
  return row ? Math.round(row.rate_multiplier * 100) : 150;
};

// Helper: get tier tag colour (AntD preset names, adapted to light/dark by the theme algorithm)
export const getTierColor = (tier: number, _inRest: boolean): string => {
  // Palette: unpaid base hours neutral, every premium tier gold. The label says which tier.
  return tier === 0 && !_inRest ? 'default' : 'gold';
};

// Helper: translate day of week from number
export const dayOfWeekFromDate = (dateStr: string): string => {
  const days = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
  return days[isoDayOfWeek(dateStr)] ?? '';
};

// Helper: translate threshold reason to Hebrew
export const translateThresholdReason = (reason: string): string => {
  const map: Record<string, string> = {
    '5-day week': 'שבוע 5 ימים',
    '6-day week': 'שבוע 6 ימים',
    '5day': 'שבוע 5 ימים',
    '6day': 'שבוע 6 ימים',
    'eve of rest': 'ערב מנוחה',
    'eve_of_rest': 'ערב מנוחה',
    'eve_rest': 'ערב מנוחה',
    'rest_day': 'יום מנוחה',
    'night_shift': 'משמרת לילה',
    'night shift': 'משמרת לילה',
    'night': 'משמרת לילה',
    'under 18': 'עובד מתחת לגיל 18',
    'eve_of_rest_5day': 'ערב מנוחה (5 ימים)',
    'eve_rest+night': 'ערב מנוחה + לילה',
  };

  // Exact match first
  if (map[reason]) return map[reason];

  // Compound reasons: split by ' + ' and translate each part
  if (reason.includes(' + ')) {
    return reason
      .split(' + ')
      .map((part) => map[part.trim()] || part.trim())
      .join(' + ');
  }

  return reason;
};

// Aggregate hours by tier across all shifts
export interface TierSummary {
  /** Row key: the tier, split by what is claimed for it */
  key: string;
  /** The overtime tier ("125%", "150% (מנוחה)") */
  tier: string;
  /** The tier's rate in percent (125, 150 ...) */
  ratePct: number;
  /** The hour itself was not paid (global pay): the whole rate is claimed, not the premium only */
  fullHour: boolean;
  hours: number;
  amount: number;
  /** What is claimed per hour (the claimed share × the period's hourly wage) */
  hourClaim: number;
  hoursAfter: number;
  amountAfter: number;
  color: string;
}

/** What is claimed for each hour of a tier row: nothing (paid), the premium only, or the hour and the premium */
export const claimText = (row: Pick<TierSummary, 'tier' | 'ratePct' | 'fullHour'>): string => {
  if (row.tier === '100%') return 'שולם בשכר';
  return row.fullHour ? `השעה והתוספת (${row.ratePct}%)` : `התוספת בלבד (${row.ratePct - 100}%)`;
};

/** Tier rows of SSOT layer 8 (presentation.overtime_screen), in its order, with the screen's labels. */
export const tierRows = (tiers: OtTierData[]): TierSummary[] =>
  tiers.map((t) => {
    const tier = getTierLabel(t);
    return {
      key: `${tier}|${t.full_hour ? 'full' : 'premium'}`, tier, ratePct: t.rate_pct, fullHour: t.full_hour,
      hours: t.hours, amount: t.amount, hourClaim: t.hour_claim, hoursAfter: t.hours_after,
      amountAfter: t.amount_after, color: getTierColor(t.tier, t.in_rest),
    };
  });

// Period summary for overtime
export interface PeriodOvertimeSummary {
  periodId: string;
  firstMonth: string;
  lastMonth: string;
  hourlyWage: number;
  salaryInputAmount: number;
  minimumApplied: boolean;
  tierSummary: TierSummary[];
  totalHours: number;
  regularHours: number;
  otHours: number;
  totalClaim: number;
  completionAmount: number; // layer 8: (hourly_wage - salary_input) * regular_hours if minimum_applied
  shiftsCount: number;
  /** Σ of the tier rows' hours (layer 8) */
  tierHours: number;
  status: string;
  lastYear: number;
  /** Global pay: a sentence on why the hour itself is claimed too (empty when not global) */
  globalNote: string;
}

const hrsText = (h: number): string => h.toFixed(2).replace(/\.?0+$/, '');

/**
 * Global pay: why the whole hour is claimed and not the premium only, in plain words.
 * Empty when no hour of the period was unpaid.
 */
export const globalPayNote = (
  shifts: ShiftData[],
  salaryType: string | undefined,
  dayHours: number | null | undefined,
): string => {
  const any = shifts.some((sh) => sh.pricing_breakdown?.some((pb) => pb.unpaid_base));
  if (!any) return '';
  if (salaryType === 'daily' || salaryType === 'per_shift') {
    const what = salaryType === 'daily' ? 'השכר היומי' : 'השכר למשמרת';
    const day = dayHours ? ` של ${hrsText(dayHours)} שעות` : '';
    return `השכר בתקופה זו גלובלי. ${what} שילם לכל היותר על יום עבודה מלא${day}, ולכן על כל שעה שמעבר לכך נתבע מלוא ערך השעה ועוד התוספת, ולא התוספת בלבד.`;
  }
  return 'השכר בתקופה זו גלובלי. השכר החודשי שילם רק על השעות הרגילות, ולכן על כל שעה נוספת נתבע מלוא ערך השעה ועוד התוספת, ולא התוספת בלבד.';
};

/** The hours a global daily / per-shift wage pays for, when they are the same in every month: a
 * minor's full day is 8 hours and grows to 8.4 at 18 */
export const oneDayCover = (records: { daily_pay_covers_hours?: number | null }[]): number | null => {
  const hours = new Set(records.map((r) => r.daily_pay_covers_hours ?? null));
  return hours.size === 1 ? [...hours][0] : null;
};

/** A shift before the worker's 18th birthday (overtime SKILL §Under 18) */
export const isYouthShift = (shift: ShiftData): boolean => (shift.threshold_reason || '').includes('under 18');

/** Under 18: until when, how many shifts, and how their overtime is counted. Empty when there are none. */
export const youthNote = (shifts: ShiftData[]): string => {
  const young = shifts.filter(isYouthShift);
  if (!young.length) return '';
  const all = young.length === shifts.length;
  const which = all
    ? 'בכל המשמרות טרם מלאו לעובד 18 שנה.'
    : `${countText(young.length, 'משמרת אחת', 'משמרות')} (עד ${formatDate(young.map(shiftDay).sort()[young.length - 1])}) נעשו לפני שמלאו לעובד 18 שנה.`;
  const rule = 'השעות הנוספות נספרות מעל 8 שעות ביום, מעל 7 שעות בערב מנוחה או חג ומעל 40 שעות בשבוע, לפי חוק עבודת הנוער.';
  return all ? `${which} ${rule}` : `${which} בהן ${rule} ביתר המשמרות חל הסף הרגיל.`;
};

/** Threshold reason with the eve's name: "ערב מנוחה – ערב יום כיפור" */
export const thresholdReasonText = (shift: ShiftData): string => {
  const base = translateThresholdReason(shift.threshold_reason);
  if (!shift.eve_name) return base;
  return base.replace('ערב מנוחה', `ערב מנוחה – ${shift.eve_name}`);
};

/** Rest label with the rest's name: "מנוחה – שבת" */
export const restText = (shift: ShiftData): string =>
  shift.rest_name ? `מנוחה – ${shift.rest_name}` : 'מנוחה';
