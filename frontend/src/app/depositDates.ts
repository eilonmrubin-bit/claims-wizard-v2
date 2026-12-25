/** Dates of the severance deposit periods that follow the form: the employment periods (`snap_ids`, as in
 *  snapDates.ts), and the day the pension order starts to insure the worker by age (`from_age`). */
import type { SSOTInput } from '../types';
import { earliestEmploymentStart, isIsoDate } from './formValidation';

export interface DepositPeriod {
  start: string;
  end: string;
  /** The employment periods its dates follow */
  snap_ids?: string[];
  /** The start is the worker's birthday at the order's age, and follows it */
  from_age?: boolean;
}

/** The order's age, as in backend app/utils/pension_eligibility.py. Orders without an age condition: the general one */
export function pensionAge(input: SSOTInput): number {
  if (input.industry === 'metal' || input.industry === 'metal_large') return 18;
  return input.claim_document?.plaintiff_gender === 'female' ? 20 : 21;
}

/** The day the worker reaches that age (1 January without a full birth date). null = it is not after the start of the work */
export function pensionAgeDate(input: SSOTInput): string | null {
  const { birth_date: full, birth_year: year } = input.personal_details ?? {};
  const birthday = isIsoDate(full) ? full : year ? `${year}-01-01` : null;
  const start = earliestEmploymentStart(input);
  if (!birthday || !start) return null;
  const age = pensionAge(input);
  // born on 29 February: 1 March in a common year (backend app/utils/age.py); a leap year + 20 is a leap year
  const day = birthday.endsWith('02-29') && age !== 20 ? '-03-01' : birthday.slice(4);
  const reached = `${Number(birthday.slice(0, 4)) + age}${day}`;
  return reached > start ? reached : null;
}

export const depositPeriodsOf = (input: SSOTInput): DepositPeriod[] =>
  (input.right_specific_inputs?.severance?.deposit_periods as DepositPeriod[] | undefined) ?? [];
