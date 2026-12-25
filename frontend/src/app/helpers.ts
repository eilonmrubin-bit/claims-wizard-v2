import dayjs from 'dayjs';
import { SALARY_PLAUSIBLE_RANGE } from './constants';
import { holidayWorkFromList } from './holidayWork';
import type { HolidayId, NetToGrossMethod, SSOTInput, SalaryTier, TimeRange, PerDayShifts, ShiftEntry } from '../types';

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
  return endMins <= startMins; // equal times = 24 hours, as in the week editor (weekUtils.ts)
};

/** Minutes of the break ranges that fall inside a shift, and the start of the break when there is exactly one */
const breaksInShift = (shift: TimeRange, breaks: TimeRange[]): { minutes: number; start?: string } => {
  const s = timeToMinutes(shift.start_time);
  let e = timeToMinutes(shift.end_time);
  if (e <= s) e += 24 * 60;
  let minutes = 0;
  const inside: { start: number; length: number; full: boolean }[] = [];
  for (const b of breaks) {
    const bs = timeToMinutes(b.start_time);
    let be = timeToMinutes(b.end_time);
    if (be <= bs) be += 24 * 60;
    // A break after midnight belongs to an overnight shift's next-day part
    let best = 0;
    let bestStart = bs;
    for (const off of [0, 24 * 60]) {
      const ov = Math.min(e, be + off) - Math.max(s, bs + off);
      if (ov > best) { best = ov; bestStart = bs + off; }
    }
    if (best > 0) {
      minutes += best;
      inside.push({ start: bestStart, length: best, full: best === be - bs });
    }
  }
  const start = inside.length === 1 && inside[0].full ? minutesToTimeStr(inside[0].start) : undefined;
  return { minutes, start };
};

/** A shift entry from time ranges, with its break minutes (and exact break start) taken from break ranges */
const shiftFromRanges = (shift: TimeRange, breaks: TimeRange[]): ShiftEntry => {
  const br = breaksInShift(shift, breaks);
  const entry: ShiftEntry = { start_time: shift.start_time, end_time: shift.end_time, break_minutes: br.minutes };
  if (br.start && br.minutes > 0) entry.break_start = br.start;
  return entry;
};

/**
 * A day as the calculation reads it, in the editor's format (every shift has break_minutes).
 * Mirrors the backend: per_day breaks if the day has any, else the pattern's default breaks.
 */
export const normalizeDay = (day: PerDayShifts, defaultBreaks: TimeRange[]): PerDayShifts => {
  const shifts = day.shifts || [];
  const allNumeric = shifts.every((sh) => typeof sh.break_minutes === 'number');
  const hasOwnBreak = shifts.some((sh) => (sh.break_minutes ?? 0) > 0) || (day.breaks?.length ?? 0) > 0;
  if (allNumeric && day.breaks === undefined && (hasOwnBreak || defaultBreaks.length === 0)) return day;
  const ranges = hasOwnBreak ? (day.breaks || []) : defaultBreaks;
  return {
    shifts: shifts.map((sh) => {
      if (hasOwnBreak && typeof sh.break_minutes === 'number') return sh;
      const fromRanges = shiftFromRanges(sh, ranges);
      return { ...sh, break_minutes: fromRanges.break_minutes, ...(fromRanges.break_start ? { break_start: fromRanges.break_start } : {}) };
    }),
  };
};

/**
 * The week as the calculation reads it: every work day gets an explicit entry.
 * Work days without per_day use the pattern's default shifts and breaks (per_day > default).
 * Work days with no per_day and no default shifts are not work days for the calculation, so they are left out.
 * perDayUsesDefaultBreaks: a per_day day without breaks gets the default breaks (weekly patterns;
 * cyclic weeks become daily overrides in the backend, which have no such fallback).
 */
export const materializeWeek = (
  workDays: number[],
  perDay: Record<number, PerDayShifts>,
  defaultShifts: TimeRange[],
  defaultBreaks: TimeRange[],
  perDayUsesDefaultBreaks = true,
): { workDays: number[]; perDay: Record<number, PerDayShifts> } => {
  const out: Record<number, PerDayShifts> = {};
  let changed = false;
  for (const [k, day] of Object.entries(perDay)) {
    if (!day) { changed = true; continue; }
    const n = normalizeDay(day, perDayUsesDefaultBreaks ? defaultBreaks : []);
    if (n !== day) changed = true;
    out[Number(k)] = n;
  }
  for (const d of workDays) {
    if (out[d] || defaultShifts.length === 0) continue;
    out[d] = { shifts: defaultShifts.map((sh) => shiftFromRanges(sh, defaultBreaks)) };
    changed = true;
  }
  const days = workDays.filter((d) => out[d]);
  return {
    workDays: days.length === workDays.length ? workDays : days,
    perDay: changed ? out : perDay,
  };
};

/** A cyclic week has days that fall back to the pattern's default shifts */
export const weekUsesDefaults = (workDays: number[], perDay: Record<number, PerDayShifts> | undefined): boolean =>
  workDays.some((d) => !perDay?.[d]);

export interface ConvertedPattern {
  per_day: Record<string, { shifts: { start_time: string; end_time: string }[]; breaks?: { start_time: string; end_time: string }[] }>;
  work_days: number[];
}

/**
 * Convert frontend PerDayShifts to backend DayShifts format.
 * Each ShiftEntry has its own break_minutes which gets converted to TimeRange
 * (at break_start when it was kept from an imported break, else centred).
 * Imported days whose shifts have no break_minutes keep their own break ranges.
 * Handles anchor='ends_here' by moving overnight shifts to the previous day.
 * Returns updated work_days: days with shifts after anchor adjustments, plus work days
 * without per_day that fall back to the default shifts (when there are any).
 */
export const convertPerDayForBackend = (
  perDay: Record<number, PerDayShifts>,
  originalWorkDays: number[],
  hasDefaultShifts = false,
): ConvertedPattern => {
  // First pass: collect all shifts, handling anchor moves
  const adjustedPerDay: Record<number, { shifts: ShiftEntry[]; breaks?: TimeRange[] }> = {};

  for (const [dayStr, dayData] of Object.entries(perDay)) {
    if (!dayData) continue;
    const day = parseInt(dayStr);
    if (!adjustedPerDay[day]) adjustedPerDay[day] = { shifts: [] };
    if (dayData.breaks && (dayData.shifts || []).every((s) => typeof s.break_minutes !== 'number')) {
      adjustedPerDay[day].breaks = dayData.breaks;
    }
    for (const shift of dayData.shifts || []) {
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

    const breaks: { start_time: string; end_time: string }[] = [...(dayData.breaks || [])];
    for (const shift of dayData.shifts) {
      if (shift.break_minutes > 0) {
        const br = shift.break_start
          ? { start_time: shift.break_start, end_time: minutesToTimeStr(timeToMinutes(shift.break_start) + shift.break_minutes) }
          : breakToTimeRange(shift.break_minutes, shift.start_time, shift.end_time);
        if (br) breaks.push(br);
      }
    }

    result[dayStr] = {
      shifts,
      breaks: breaks.length > 0 ? breaks : undefined,
    };
  }

  // Compute updated work_days: days that have at least one shift after adjustment,
  // and work days without per_day (they use the default shifts)
  const updatedWorkDays = Object.entries(adjustedPerDay)
    .filter(([_, data]) => data.shifts.length > 0)
    .map(([dayStr]) => parseInt(dayStr));
  if (hasDefaultShifts) {
    for (const d of originalWorkDays) {
      if (!perDay[d] && !updatedWorkDays.includes(d)) updatedWorkDays.push(d);
    }
  }
  updatedWorkDays.sort((a, b) => a - b);

  return { per_day: result, work_days: updatedWorkDays };
};

export const getSalaryAmountWarning = (tier: SalaryTier): string | undefined => {
  const amount = parseFloat(tier.amount);
  const range = SALARY_PLAUSIBLE_RANGE[tier.type];
  if (!amount || !range) return undefined;
  if (amount < range.min || amount > range.max) {
    return `\u2066${amount.toLocaleString('he-IL')}\u2069 ₪ ${range.label} הוא סכום חריג. האם סוג השכר נכון?`;
  }
  return undefined;
};

// Get end of current month as default filing date
export const getEndOfCurrentMonth = (): string => {
  return dayjs().endOf('month').format('YYYY-MM-DD');
};

// This computer's settings that a NEW client starts with. They are written into the client
// when it is created and belong to it from then on (user, 21.12.2026; backend: preferences.seed_new_client).
export interface NewClientDefaults {
  netToGross: NetToGrossMethod;
  noticeLaw: number;
  workedHolidays: HolidayId[];
}

// Initial empty data (with the new-client defaults when given; without them for filling an old file)
export const createEmptyInput = (defaults?: NewClientDefaults): SSOTInput => ({
  case_metadata: { case_name: '', notes: '' },
  personal_details: defaults ? { birth_year: 0, net_to_gross_method: defaults.netToGross } : { birth_year: 0 },
  defendant_details: {},
  employment_periods: [],
  work_patterns: [],
  salary_tiers: [],
  rest_day: 'saturday',
  rest_hours_notice: false,
  district: 'tel_aviv',
  industry: 'general',
  filing_date: getEndOfCurrentMonth(),
  termination_reason: 'fired',
  worked_on_holidays: false,
  holiday_eve_work: 'as_eve_of_rest',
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
  ...(defaults ? {
    ...holidayWorkFromList(defaults.workedHolidays),
    claim_document: {
      // claimed unless the lawyer states that a contract or a notice was given (user, 24.12.2026)
      no_employment_notice: true,
      manual_items: { notice_law: defaults.noticeLaw },
    },
  } : {}),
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
  // Empty (null) list items from a damaged file are dropped
  if (Array.isArray(fallback)) return Array.isArray(value) ? value.filter((v) => v !== null && v !== undefined) : fallback;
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
  // null = the user emptied the date; only a client that never had one gets the default
  if (raw.filing_date === null) out.filing_date = null;
  // null = a questionnaire client who still works there: the lawyer chooses (user, 25.12.2026). An
  // unanswered reason arrives from the server as "fired" (questionnaire_import.questionnaire_case)
  if (raw.termination_reason === null) out.termination_reason = null;
  return out as unknown as SSOTInput;
};
