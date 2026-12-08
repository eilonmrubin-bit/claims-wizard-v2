import dayjs from 'dayjs';
import { SALARY_PLAUSIBLE_RANGE } from './constants';
import type { SSOTInput, SalaryTier, TimeRange, PerDayShifts, ShiftEntry } from '../types';

// Helper: generate unique ID
export const generateId = (): string => {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
};

// Time conversion helpers
export const timeToMinutes = (timeStr: string): number => {
  if (!timeStr) return 0;
  const [h, m] = timeStr.split(':').map(Number);
  return h * 60 + m;
};

export const minutesToTimeStr = (mins: number): string => {
  const normalizedMins = ((mins % (24 * 60)) + 24 * 60) % (24 * 60);
  const h = Math.floor(normalizedMins / 60);
  const m = normalizedMins % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`;
};

// Convert break_minutes to TimeRange centered in the shift
export const breakToTimeRange = (breakMinutes: number, shiftStart: string, shiftEnd: string): TimeRange | null => {
  if (breakMinutes <= 0) return null;
  const sMins = timeToMinutes(shiftStart);
  let eMins = timeToMinutes(shiftEnd);
  // Handle overnight shifts
  if (eMins <= sMins) eMins += 24 * 60;
  const mid = Math.floor((sMins + eMins) / 2);
  const half = Math.floor(breakMinutes / 2);
  return {
    start_time: minutesToTimeStr(mid - half),
    end_time: minutesToTimeStr(mid - half + breakMinutes),
  };
};

/**
 * Check if a shift crosses midnight (end time earlier than start time).
 */
export const isOvernightShift = (shift: { start_time: string; end_time: string }): boolean => {
  if (!shift.start_time || !shift.end_time) return false;
  const startMins = timeToMinutes(shift.start_time);
  const endMins = timeToMinutes(shift.end_time);
  return endMins < startMins;
};

export interface ConvertedPattern {
  per_day: Record<string, { shifts: { start_time: string; end_time: string }[]; breaks?: { start_time: string; end_time: string }[] }>;
  work_days: number[];
}

/**
 * Convert frontend PerDayShifts to backend DayShifts format.
 * Each ShiftEntry has its own break_minutes which gets converted to TimeRange.
 * Handles anchor='ends_here' by moving overnight shifts to the previous day.
 * Returns updated work_days reflecting actual days with shifts after anchor adjustments.
 */
export const convertPerDayForBackend = (
  perDay: Record<number, PerDayShifts>,
  _originalWorkDays: number[],
): ConvertedPattern => {
  // First pass: collect all shifts, handling anchor moves
  const adjustedPerDay: Record<number, { shifts: ShiftEntry[] }> = {};

  for (const [dayStr, dayData] of Object.entries(perDay)) {
    const day = parseInt(dayStr);
    if (!adjustedPerDay[day]) adjustedPerDay[day] = { shifts: [] };
    for (const shift of dayData.shifts) {
      if (shift.anchor === 'ends_here' && isOvernightShift(shift)) {
        // Move to previous day (0=Sunday → 6=Saturday wraps)
        const prevDay = (day - 1 + 7) % 7;
        if (!adjustedPerDay[prevDay]) adjustedPerDay[prevDay] = { shifts: [] };
        adjustedPerDay[prevDay].shifts.push({ ...shift, anchor: 'starts_here' });
      } else {
        adjustedPerDay[day].shifts.push(shift);
      }
    }
  }

  // Second pass: convert to backend format
  const result: Record<string, { shifts: { start_time: string; end_time: string }[]; breaks?: { start_time: string; end_time: string }[] }> = {};

  for (const [dayStr, dayData] of Object.entries(adjustedPerDay)) {
    if (dayData.shifts.length === 0) continue;

    const shifts = dayData.shifts.map(s => ({
      start_time: s.start_time,
      end_time: s.end_time,
    }));

    const breaks: { start_time: string; end_time: string }[] = [];
    for (const shift of dayData.shifts) {
      if (shift.break_minutes > 0) {
        const br = breakToTimeRange(shift.break_minutes, shift.start_time, shift.end_time);
        if (br) breaks.push(br);
      }
    }

    result[dayStr] = {
      shifts,
      breaks: breaks.length > 0 ? breaks : undefined,
    };
  }

  // Compute updated work_days: days that have at least one shift after adjustment
  const updatedWorkDays = Object.entries(adjustedPerDay)
    .filter(([_, data]) => data.shifts.length > 0)
    .map(([dayStr]) => parseInt(dayStr))
    .sort((a, b) => a - b);

  return { per_day: result, work_days: updatedWorkDays };
};

export const getSalaryAmountWarning = (tier: SalaryTier): string | undefined => {
  const amount = parseFloat(tier.amount);
  const range = SALARY_PLAUSIBLE_RANGE[tier.type];
  if (!amount || !range) return undefined;
  if (amount < range.min || amount > range.max) {
    return `₪${amount.toLocaleString('he-IL')} ${range.label} נראה לא סביר — האם סוג השכר נכון?`;
  }
  return undefined;
};

// Get end of current month as default filing date
export const getEndOfCurrentMonth = (): string => {
  return dayjs().endOf('month').format('YYYY-MM-DD');
};

// Initial empty data
export const createEmptyInput = (): SSOTInput => ({
  case_metadata: { case_name: '', notes: '' },
  personal_details: { birth_year: 0 },
  defendant_details: {},
  employment_periods: [],
  work_patterns: [],
  salary_tiers: [],
  rest_day: 'saturday',
  district: 'tel_aviv',
  industry: 'general',
  filing_date: getEndOfCurrentMonth(),
  termination_reason: 'fired',
  seniority_input: { method: 'prior_plus_pattern', prior_months: 0 },
  right_toggles: {
    overtime: { enabled: true },
    holidays: { enabled: true },
    severance: { enabled: true },
    training_fund: { enabled: false },
    travel: { enabled: true },
  },
  deductions_input: {},
  right_specific_inputs: {},
  training_fund_tiers: [],
  travel_distance_km: null,
  lodging_input: null,
});

// Format months as "X שנים ו-Y חודשים"
export const formatMonthsDisplay = (totalMonths: number): string => {
  if (totalMonths === 0) return '0 חודשים';

  const years = Math.floor(totalMonths / 12);
  const months = totalMonths % 12;

  if (years === 0) {
    return months === 1 ? 'חודש' : `${months} חודשים`;
  }

  const yearsStr = years === 1 ? 'שנה' : `${years} שנים`;

  if (months === 0) {
    return yearsStr;
  }

  const monthsStr = months === 1 ? 'חודש' : `${months} חודשים`;
  // "ו-" before a digit ("ו-3 חודשים"), "ו" joined to a word ("וחודש")
  return months === 1 ? `${yearsStr} ו${monthsStr}` : `${yearsStr} ו-${monthsStr}`;
};

const isPlainObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

// Fill what a loaded case is missing from the empty case, so an old or partial file still opens
// (fields inside objects are filled only for the descriptive sections, never for calculation settings)
const fillDefaults = (value: unknown, fallback: unknown, fillFields: boolean): unknown => {
  if (value === undefined || value === null) return fallback;
  if (fallback === null) return value;
  if (Array.isArray(fallback)) return Array.isArray(value) ? value : fallback;
  if (isPlainObject(fallback)) {
    if (!isPlainObject(value)) return fallback;
    if (!fillFields) return value;
    const merged: Record<string, unknown> = { ...value };
    for (const [k, def] of Object.entries(fallback)) {
      if ((merged[k] === undefined || merged[k] === null) && def !== null) merged[k] = def;
    }
    return merged;
  }
  return typeof value === typeof fallback ? value : fallback;
};

export const normalizeInput = (raw: unknown): SSOTInput => {
  const empty = createEmptyInput() as unknown as Record<string, unknown>;
  if (!isPlainObject(raw)) return empty as unknown as SSOTInput;
  const out: Record<string, unknown> = { ...raw };
  const descriptive = ['case_metadata', 'personal_details', 'defendant_details'];
  for (const k of Object.keys(empty)) {
    out[k] = fillDefaults(raw[k], empty[k], descriptive.includes(k));
  }
  return out as unknown as SSOTInput;
};
