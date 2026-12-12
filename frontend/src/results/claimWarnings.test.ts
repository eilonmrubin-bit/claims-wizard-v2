import { describe, expect, it } from 'vitest';
import { endedOverSevenYearsAgo } from './claimWarnings';

describe('endedOverSevenYearsAgo', () => {
  it('is true only when the filing is more than 7 years after the last end', () => {
    const periods = [{ end: '2015-09-21' }, { end: '2014-01-01' }];
    expect(endedOverSevenYearsAgo({ employment_periods: periods, filing_date: '2022-10-06' })).toBe(true);
    expect(endedOverSevenYearsAgo({ employment_periods: periods, filing_date: '2022-09-21' })).toBe(false);
    expect(endedOverSevenYearsAgo({ employment_periods: periods, filing_date: '2020-01-01' })).toBe(false);
  });

  it('is false without a filing date or an end date', () => {
    expect(endedOverSevenYearsAgo({ employment_periods: [{ end: '2010-01-01' }] })).toBe(false);
    expect(endedOverSevenYearsAgo({ employment_periods: [], filing_date: '2026-01-01' })).toBe(false);
    expect(endedOverSevenYearsAgo(null)).toBe(false);
  });
});
