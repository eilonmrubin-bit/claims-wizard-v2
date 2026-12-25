import { describe, expect, it } from 'vitest';
import { createEmptyInput } from './helpers';
import { depositPeriodsOf, pensionAgeDate, type DepositPeriod } from './depositDates';
import { settleSnaps } from './snapDates';
import type { SSOTInput } from '../types';

const WORK = { id: 'e1', start: '2020-01-01', end: '2024-12-31' };
const form = (rows: DepositPeriod[], birth_year = 2001, birth_date: string | null = null): SSOTInput => {
  const empty = createEmptyInput();
  return {
    ...empty, employment_periods: [WORK], industry: 'general',
    personal_details: { ...empty.personal_details, birth_year, birth_date },
    right_specific_inputs: { severance: { deposit_periods: rows } },
  };
};
const edit = (input: SSOTInput, patch: Partial<SSOTInput>) => settleSnaps(input, { ...input, ...patch });
const born = (input: SSOTInput, birth_date: string | null, birth_year = 2001) => (
  { personal_details: { ...input.personal_details, birth_date, birth_year } });

describe('the age from which the pension order insures', () => {
  it('by the full date or 1 January, the gender and the industry', () => {
    expect(pensionAgeDate(form([]))).toBe('2022-01-01');
    expect(pensionAgeDate(form([], 2001, '2001-05-05'))).toBe('2022-05-05');
    expect(pensionAgeDate(form([], 2000, '2000-02-29'))).toBe('2021-03-01');
    expect(pensionAgeDate({ ...form([]), claim_document: { plaintiff_gender: 'female' } })).toBe('2021-01-01');
    expect(pensionAgeDate({ ...form([], 2003), industry: 'metal' })).toBe('2021-01-01');
    expect(pensionAgeDate({ ...form([]), industry: 'construction' })).toBe('2022-01-01');
  });
  it('none when the worker was already that age, or without a birth year', () => {
    expect(pensionAgeDate(form([], 1990))).toBeNull();
    expect(pensionAgeDate(form([], 0))).toBeNull();
  });
});

describe('deposit periods that follow the form', () => {
  const both = { start: '2022-01-01', end: '2024-12-31', snap_ids: ['e1'], from_age: true };
  it('the start follows the birthday and the end the employment', () => {
    const input = form([both]);
    const next = edit(edit(input, born(input, '2001-05-05')), { employment_periods: [{ ...WORK, end: '2024-10-31' }] });
    expect(depositPeriodsOf(next)[0]).toMatchObject({ start: '2022-05-05', end: '2024-10-31', from_age: true });
  });
  it('a birth year being typed does not detach it', () => {
    const input = form([both]);
    const next = edit(edit(input, born(input, null, 0)), born(input, null, 2002));
    expect(depositPeriodsOf(next)[0]).toMatchObject({ start: '2023-01-01', from_age: true });
  });
  it('a start typed by hand stays', () => {
    const input = form([both]);
    const typed = edit(input, { right_specific_inputs: { severance: { deposit_periods: [{ ...both, start: '2022-07-01' }] } } });
    const next = edit(typed, born(input, '2001-05-05'));
    expect(depositPeriodsOf(next)[0].start).toBe('2022-07-01');
    expect(depositPeriodsOf(next)[0].from_age).toBeUndefined();
  });
  it('without the age, both dates follow the employment; dates typed by hand never move', () => {
    const input = form([{ start: WORK.start, end: WORK.end, snap_ids: ['e1'] }, { start: '2021-01-01', end: '2021-06-30' }]);
    const next = edit(input, { employment_periods: [{ ...WORK, start: '2019-06-01' }] });
    expect(depositPeriodsOf(next).map((p) => p.start)).toEqual(['2019-06-01', '2021-01-01']);
    expect(edit(input, { industry: 'halls' }).right_specific_inputs).toBe(input.right_specific_inputs);
  });
});
