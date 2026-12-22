import { describe, expect, it } from 'vitest';
import type { SSOTInput } from '../../types';
import { createEmptyInput } from '../helpers';
import { nearYearDismissal } from './conditionFields';

const fired = (...periods: [string, string][]): SSOTInput => ({
  ...createEmptyInput(),
  termination_reason: 'fired',
  employment_periods: periods.map(([start, end], i) => ({ id: `${i}`, start, end })),
});

// The same cases as the server's test (backend/tests/test_review_2212.py)
describe('nearYearDismissal', () => {
  it.each([
    ['2024-01-23', false], // 329 days
    ['2024-01-24', true], // 330
    ['2024-02-23', true], // 360
    ['2024-02-28', true], // 365: this year has 366
    ['2024-02-29', false], // a whole year
  ])('from 01.03.2023 to %s: %s', (end, expected) => {
    expect(nearYearDismissal(fired(['2023-03-01', end]))).toBe(expected);
  });

  it('looks at the last continuous employment', () => {
    expect(nearYearDismissal(fired(['2021-01-01', '2022-12-31'], ['2023-09-01', '2024-08-10']))).toBe(true);
    expect(nearYearDismissal(fired(['2022-01-01', '2022-05-31'], ['2023-02-01', '2023-08-15']))).toBe(false);
  });

  it('a short break counts for nothing', () => {
    expect(nearYearDismissal(fired(['2023-08-01', '2024-01-10'], ['2023-01-01', '2023-06-30']))).toBe(true);
  });

  it('only when fired', () => {
    expect(nearYearDismissal({ ...fired(['2023-03-01', '2024-02-10']), termination_reason: 'resigned' })).toBe(false);
  });
});
