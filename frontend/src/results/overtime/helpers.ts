import type { ShiftData } from '../types';
import { formatDate, isoDayOfWeek } from '../format';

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

// Helper: get tier label
const getTierLabel = (tier: number, inRest: boolean): string => {
  const baseLabels: Record<number, string> = { 0: '100%', 1: '125%', 2: '150%' };
  const restLabels: Record<number, string> = { 0: '150% (מנוחה)', 1: '175% (מנוחה)', 2: '200% (מנוחה)' };
  return inRest ? restLabels[tier] : baseLabels[tier];
};

// Helper: get claim percentage label (what we actually claim, not the full rate)
export const getClaimLabel = (tier: number, inRest: boolean): string => {
  const claimPct: Record<string, number> = {
    '0-false': 0, '1-false': 25, '2-false': 50,
    '0-true': 50, '1-true': 75, '2-true': 100,
  };
  return `${claimPct[`${tier}-${inRest}`]}%`;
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

/** Calculate hours summary from array of shifts */
export const calcHoursSummary = (shifts: ShiftData[]) => {
  const regular = shifts.reduce((s, sh) => s + sh.regular_hours, 0);
  const ot1 = shifts.reduce((s, sh) => s + sh.ot_tier1_hours, 0);
  const ot2 = shifts.reduce((s, sh) => s + sh.ot_tier2_hours, 0);
  const total = shifts.reduce((s, sh) => s + sh.net_hours, 0);
  const claim = shifts.reduce((s, sh) => s + (sh.claim_amount || 0), 0);
  // Hours inside a rest window (weekly rest or holiday): priced 150%/175%/200%, not "regular"
  const restRegular = shifts.reduce((s, sh) => s + (sh.rest_window_regular_hours || 0), 0);
  const restOt1 = shifts.reduce((s, sh) => s + (sh.rest_window_ot_tier1_hours || 0), 0);
  const restOt2 = shifts.reduce((s, sh) => s + (sh.rest_window_ot_tier2_hours || 0), 0);
  return { regular, ot1, ot2, total, claim, restRegular, restOt1, restOt2 };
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
  color: string;
}

const RATE_PCT: Record<string, number> = {
  '100%': 100, '125%': 125, '150%': 150, '150% (מנוחה)': 150, '175% (מנוחה)': 175, '200% (מנוחה)': 200,
};

/** What is claimed for each hour of a tier row: nothing (paid), the premium only, or the hour and the premium */
export const claimText = (row: Pick<TierSummary, 'tier' | 'ratePct' | 'fullHour'>): string => {
  if (row.tier === '100%') return 'שולם בשכר';
  return row.fullHour ? `השעה והתוספת (${row.ratePct}%)` : `התוספת בלבד (${row.ratePct - 100}%)`;
};

/** The claimed share of the hourly wage for a tier row (1.25 for the hour and the premium, 0.25 for the premium) */
export const claimMultiplier = (row: Pick<TierSummary, 'tier' | 'ratePct' | 'fullHour'>): number =>
  row.tier === '100%' ? 0 : (row.fullHour ? row.ratePct : row.ratePct - 100) / 100;

export const aggregateByTier = (shifts: ShiftData[]): TierSummary[] => {
  const tierMap: Record<string, TierSummary> = {};

  shifts.forEach((shift) => {
    if (shift.pricing_breakdown) {
      shift.pricing_breakdown.forEach((item) => {
        const label = getTierLabel(item.tier, item.in_rest);
        // Global pay: the hour was never paid, so the whole rate is claimed (backend marks it)
        const fullHour = !!item.unpaid_base;
        const key = `${label}|${fullHour ? 'full' : 'premium'}`;
        if (!tierMap[key]) {
          tierMap[key] = {
            key, tier: label, ratePct: RATE_PCT[label] ?? 100, fullHour,
            hours: 0, amount: 0, color: getTierColor(item.tier, item.in_rest),
          };
        }
        tierMap[key].hours += item.hours;
        tierMap[key].amount += item.claim_amount;
      });
    }
  });

  // Sort by percentage (regular first, then rest); in each tier the premium-only row first
  const order = ['100%', '125%', '150%', '150% (מנוחה)', '175% (מנוחה)', '200% (מנוחה)'];
  return order.flatMap((tier) => [tierMap[`${tier}|premium`], tierMap[`${tier}|full`]].filter(Boolean));
};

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
  completionAmount: number; // (hourly_wage - salary_input) * regular_hours if minimum_applied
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

/** Threshold reason with the eve's name: "ערב מנוחה – ערב יום כיפור" */
export const thresholdReasonText = (shift: ShiftData): string => {
  const base = translateThresholdReason(shift.threshold_reason);
  if (!shift.eve_name) return base;
  return base.replace('ערב מנוחה', `ערב מנוחה – ${shift.eve_name}`);
};

/** Rest label with the rest's name: "מנוחה – שבת" */
export const restText = (shift: ShiftData): string =>
  shift.rest_name ? `מנוחה – ${shift.rest_name}` : 'מנוחה';
