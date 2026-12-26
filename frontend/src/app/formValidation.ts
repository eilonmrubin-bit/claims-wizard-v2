/**
 * Field-level input checks shared by the form sections and the progress indicator.
 * Pure UI validation: says whether an entered value is usable, never calculates anything.
 */
import type { SSOTInput } from '../types';

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export const isIsoDate = (value: string | null | undefined): value is string =>
  !!value && ISO_DATE.test(value);

/** Earliest employment-period start (ISO), or undefined when none is filled */
export function earliestEmploymentStart(formData: SSOTInput): string | undefined {
  const starts = (formData.employment_periods ?? []).map((p) => p?.start).filter(isIsoDate).sort();
  return starts[0];
}

export const ADULT_AGE = 18;
export const MAX_WORKER_AGE = 100;

/** Allowed birth years: before the employment start (or today when no period yet), at most 100 years.
 *  Workers under 18 are allowed (user, 24.12.2026). */
export function birthYearRange(formData: SSOTInput): { min: number; max: number } {
  const start = earliestEmploymentStart(formData);
  const refYear = start ? Number(start.slice(0, 4)) : new Date().getFullYear();
  return { min: refYear - MAX_WORKER_AGE, max: refYear - 1 };
}

export function birthYearError(formData: SSOTInput): string | undefined {
  const year = formData.personal_details?.birth_year;
  if (!year) return undefined;
  if (!Number.isInteger(year)) return 'שנה לא תקינה';
  const { min, max } = birthYearRange(formData);
  if (year > max) return earliestEmploymentStart(formData) ? 'צריכה להיות לפני תחילת העבודה' : 'שנה מאוחרת מדי';
  if (year < min) return 'שנה מוקדמת מדי';
  return undefined;
}

/** Age at the first employment start, when it is under 18. Without a full birth date the birthday is
 *  1 January of the birth year, as in the calculation (backend app/utils/age.py). */
export function minorAgeAtStart(formData: SSOTInput): number | undefined {
  const start = earliestEmploymentStart(formData);
  const year = formData.personal_details?.birth_year;
  if (!start || !year || birthYearError(formData)) return undefined;
  const date = formData.personal_details.birth_date;
  const birthday = isIsoDate(date) ? date : `${year}-01-01`;
  const age = Number(start.slice(0, 4)) - Number(birthday.slice(0, 4)) - (start.slice(5) < birthday.slice(5) ? 1 : 0);
  return age < ADULT_AGE ? age : undefined;
}

/** From this age the general pension order insures a worker (a woman from 20) */
const INSURED_AGE = 21;

/** Ask for the full birth date: the worker may have been under 21 at the start, judging by the year alone
 *  (under 18: the youth minimum wage and hours; under 21: severance deposits from the order's age, user 25.12.2026) */
export function asksBirthDate(formData: SSOTInput): boolean {
  if (formData.personal_details?.birth_date) return true;
  const start = earliestEmploymentStart(formData);
  const year = formData.personal_details?.birth_year;
  return !!start && !!year && !birthYearError(formData) && Number(start.slice(0, 4)) - year <= INSURED_AGE;
}

/** Israeli ID number check digit (warning only) */
export function israeliIdWarning(id: string | undefined): string | undefined {
  const trimmed = (id ?? '').trim();
  if (!trimmed) return undefined;
  if (!/^\d{5,9}$/.test(trimmed)) return 'מספר ת״ז לא תקין';
  const digits = trimmed.padStart(9, '0');
  let sum = 0;
  for (let i = 0; i < 9; i++) {
    let d = Number(digits[i]) * ((i % 2) + 1);
    if (d > 9) d -= 9;
    sum += d;
  }
  return sum % 10 === 0 ? undefined : 'ספרת ביקורת שגויה';
}

export const MAX_SALARY_AMOUNT = 1_000_000;

/** Entered amount that can't be right (shown at the field); an empty/zero amount is "missing", not invalid */
export function salaryAmountInvalid(amount: string | undefined): string | undefined {
  const value = Number(amount);
  if (!Number.isFinite(value)) return 'סכום לא תקין';
  if (value < 0) return 'סכום שלילי';
  if (value > MAX_SALARY_AMOUNT) return `סכום מרבי ${MAX_SALARY_AMOUNT.toLocaleString('he-IL')}`;
  return undefined;
}

export function salaryAmountError(amount: string | undefined): string | undefined {
  if (amount === undefined || amount === '' || Number(amount) === 0) return 'יש להזין סכום';
  return salaryAmountInvalid(amount);
}

/** End-before-start message for the end-date field (empty dates are left to the progress indicator) */
export function endBeforeStartError(start: string | undefined, end: string | undefined): string | undefined {
  return isIsoDate(start) && isIsoDate(end) && end < start ? 'לפני תאריך ההתחלה' : undefined;
}

/** Date range problem of one item (empty dates, end before start), or undefined */
export function dateRangeError(start: string | undefined, end: string | undefined): string | undefined {
  if (!isIsoDate(start) && !isIsoDate(end)) return 'יש להזין תאריכים';
  if (!isIsoDate(start)) return 'יש להזין תאריך התחלה';
  if (!isIsoDate(end)) return 'יש להזין תאריך סיום';
  if (end < start) return 'תאריך הסיום לפני תאריך ההתחלה';
  return undefined;
}

/** Keep the first number found in pasted/typed text ("שנת 1985" -> "1985", "1985.7" -> "1985") */
// An emptied field is empty ('' for InputNumber); NaN means "not a number" and brings the last value back
export const parseInteger = (text: string | undefined): number | '' => {
  if (!text?.trim()) return '';
  const match = text?.match(/\d+/)?.[0];
  return match ? Number(match) : NaN;
};

/** Keep a decimal number from text ("₪ 5,000.50" -> "5000.50"); a leading minus is kept so it can be flagged */
export const parseDecimal = (text: string | undefined): number | '' => {
  if (!text?.trim()) return '';
  const match = text?.replace(/,/g, '').match(/-?\d+(\.\d*)?(e[+-]?\d+)?/i);
  return match ? Number(match[0]) : NaN;
};

export interface DateRange { start?: string; end?: string }

export const displayIso = (iso: string) => `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;

export const addDays = (iso: string, days: number): string => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
};

/**
 * First pair of items on one axis whose dates overlap (1-based numbers, as shown in the form).
 * Same rule as the server (weaver validator: overlap within an axis), so the section turns red
 * before the calculation instead of failing after it. Items with invalid dates are skipped.
 */
export function firstOverlap(items: DateRange[] | undefined): [number, number] | undefined {
  const ranged = (items ?? [])
    .map((it, i) => ({ start: it?.start, end: it?.end, n: i + 1 }))
    .filter((it): it is { start: string; end: string; n: number } => isIsoDate(it.start) && isIsoDate(it.end) && it.start <= it.end)
    .sort((a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : a.n - b.n));
  for (let i = 1; i < ranged.length; i++) {
    for (let j = 0; j < i; j++) {
      if (ranged[i].start <= ranged[j].end) {
        const [a, b] = [ranged[j].n, ranged[i].n].sort((x, y) => x - y);
        return [a, b];
      }
    }
  }
  return undefined;
}

/** First stretch of an employment period not covered by any of `covering` (patterns or salary tiers).
 *  Same rule as the server's coverage check. */
export function firstUncoveredRange(periods: DateRange[] | undefined, covering: DateRange[] | undefined): { start: string; end: string } | undefined {
  const cover = (covering ?? [])
    .filter((c): c is { start: string; end: string } => isIsoDate(c?.start) && isIsoDate(c?.end) && c.start <= c.end)
    .sort((a, b) => (a.start < b.start ? -1 : 1));
  for (const p of periods ?? []) {
    if (!isIsoDate(p?.start) || !isIsoDate(p?.end) || p.end < p.start) continue;
    let pos = p.start;
    for (const c of cover) {
      if (c.end < pos || c.start > p.end) continue;
      if (c.start > pos) return { start: pos, end: addDays(c.start, -1) };
      pos = addDays(c.end, 1);
      if (pos > p.end) break;
    }
    if (pos <= p.end) return { start: pos, end: p.end };
  }
  return undefined;
}

/** The same stretch as "מ-DD.MM.YYYY עד DD.MM.YYYY" */
export function firstUncovered(periods: DateRange[] | undefined, covering: DateRange[] | undefined): string | undefined {
  const range = firstUncoveredRange(periods, covering);
  return range && `מ-${displayIso(range.start)} עד ${displayIso(range.end)}`;
}

/** Latest employment-period end (ISO), or undefined when none is filled */
export function latestEmploymentEnd(formData: SSOTInput): string | undefined {
  const ends = (formData.employment_periods ?? []).map((p) => p?.end).filter(isIsoDate).sort();
  return ends[ends.length - 1];
}

/** Filing date earlier than the end of work: not allowed (user decision 10.12.2026), blocks the calculation */
export function filingBeforeEndError(formData: SSOTInput): string | undefined {
  const filing = formData.filing_date;
  const end = latestEmploymentEnd(formData);
  return isIsoDate(filing) && end && filing < end ? `לפני סיום העבודה (${displayIso(end)})` : undefined;
}
