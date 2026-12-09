import type { ShiftData } from '../types';
import { formatDate } from '../format';

// Helper: format datetime to time only
export const formatTime = (datetime: string | undefined): string => {
  if (!datetime) return '-';
  const d = new Date(datetime);
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`;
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

// Helper: get tier color
export const getTierColor = (tier: number, inRest: boolean): string => {
  if (inRest) {
    if (tier === 0) return 'var(--c-danger)'; // Light red - 150% מנוחה רגיל
    if (tier === 1) return 'var(--c-danger)'; // Medium red - 175%
    return '#E74C3C';                  // Dark red - 200%
  }
  if (tier === 0) return 'var(--c-text-2)'; // Light cyan for regular 100%
  if (tier === 1) return 'var(--c-warn)'; // Yellow for 125%
  return 'var(--c-warn)'; // Orange for 150%
};

// Helper: translate day of week from number
export const dayOfWeekFromDate = (dateStr: string): string => {
  const d = new Date(dateStr);
  const days = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
  return days[d.getDay()];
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
  return { regular, ot1, ot2, total, claim };
};

// Aggregate hours by tier across all shifts
export interface TierSummary {
  tier: string;
  hours: number;
  amount: number;
  color: string;
}

export const aggregateByTier = (shifts: ShiftData[]): TierSummary[] => {
  const tierMap: Record<string, { hours: number; amount: number; color: string }> = {};

  shifts.forEach((shift) => {
    if (shift.pricing_breakdown) {
      shift.pricing_breakdown.forEach((item) => {
        const label = getTierLabel(item.tier, item.in_rest);
        const color = getTierColor(item.tier, item.in_rest);
        if (!tierMap[label]) {
          tierMap[label] = { hours: 0, amount: 0, color };
        }
        tierMap[label].hours += item.hours;
        tierMap[label].amount += item.claim_amount;
      });
    }
  });

  // Sort by percentage (regular first, then rest)
  const order = ['100%', '125%', '150%', '150% (מנוחה)', '175% (מנוחה)', '200% (מנוחה)'];
  return order
    .filter((tier) => tierMap[tier])
    .map((tier) => ({
      tier,
      hours: tierMap[tier].hours,
      amount: tierMap[tier].amount,
      color: tierMap[tier].color,
    }));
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
}
