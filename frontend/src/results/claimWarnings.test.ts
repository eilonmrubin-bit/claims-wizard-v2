import { describe, expect, it } from 'vitest';
import { claimWarnings, endedOverSevenYearsAgo, NOTICE_LAW_WARNING, noticeLawMayBeBarred, oldSeparateJobs, SEVEN_YEARS_WARNING } from './claimWarnings';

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

describe('noticeLawMayBeBarred', () => {
  const input = (start: string, filing_date: string, no_employment_notice = true) => ({
    employment_periods: [{ start, end: '2024-01-01' }], filing_date, claim_document: { no_employment_notice },
  });

  it('counts 7 years from 30 days after the start of work', () => {
    expect(noticeLawMayBeBarred(input('2018-01-01', '2025-01-31'))).toBe(false);
    expect(noticeLawMayBeBarred(input('2018-01-01', '2025-02-01'))).toBe(true);
  });

  it('is false when the compensation is not claimed or a date is missing', () => {
    expect(noticeLawMayBeBarred(input('2010-01-01', '2025-02-01', false))).toBe(false);
    expect(noticeLawMayBeBarred({ claim_document: { no_employment_notice: true } })).toBe(false);
    expect(noticeLawMayBeBarred(null)).toBe(false);
  });

  it('shows one warning only: the end of the work covers the notice as well', () => {
    expect(claimWarnings(input('2010-01-01', '2025-02-01')).map(w => w.text)).toEqual([NOTICE_LAW_WARNING]);
    expect(claimWarnings(input('2010-01-01', '2032-02-01')).map(w => w.text)).toEqual([SEVEN_YEARS_WARNING]);
    expect(claimWarnings(input('2024-01-01', '2025-02-01', true))).toEqual([]);
  });
});

describe('oldSeparateJobs', () => {
  const jobs = (firstEnd: string, secondStart: string) => ({
    employment_periods: [{ start: '2020-01-01', end: '2024-05-31' }, { start: '2008-01-01', end: '2012-12-31' }]
      .map((p, i) => (i ? { ...p, end: firstEnd } : { ...p, start: secondStart })),
  });

  it('names a job that ended over 7 years before the filing, with more than half a year after it', () => {
    expect(oldSeparateJobs(jobs('2012-12-31', '2020-01-01'), '2026-12-01')).toEqual(['2012-12-31']);
    expect(oldSeparateJobs(jobs('2012-12-31', '2020-01-01'), '2019-12-31')).toEqual([]);
  });

  it('a break of half a year or less is the same employment', () => {
    expect(oldSeparateJobs(jobs('2012-01-31', '2012-08-01'), '2026-12-01')).toEqual([]);
    expect(oldSeparateJobs(jobs('2012-01-31', '2012-08-02'), '2026-12-01')).toEqual(['2012-01-31']);
  });

  it('nothing without a filing date', () => expect(oldSeparateJobs(jobs('2012-12-31', '2020-01-01'), null)).toEqual([]));
});
