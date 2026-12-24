import { describe, expect, it } from 'vitest';
import type { SSOTInput } from '../types';
import {
  asksBirthDate, birthYearError, dateRangeError, endBeforeStartError, filingBeforeEndError, firstOverlap, firstUncovered, israeliIdWarning, minorAgeAtStart,
  parseDecimal, parseInteger, salaryAmountError,
} from './formValidation';

describe('dateRangeError', () => {
  it('names what is missing', () => {
    expect(dateRangeError(undefined, undefined)).toBe('יש להזין תאריכים');
    expect(dateRangeError(undefined, '2020-01-01')).toBe('יש להזין תאריך התחלה');
    expect(dateRangeError('2020-01-01', '')).toBe('יש להזין תאריך סיום');
  });
  it('flags end before start, accepts a one-day range', () => {
    expect(dateRangeError('2020-02-01', '2020-01-31')).toBe('תאריך הסיום לפני תאריך ההתחלה');
    expect(dateRangeError('2020-01-01', '2020-01-01')).toBeUndefined();
    expect(endBeforeStartError('2020-02-01', '2020-01-31')).toBe('לפני תאריך ההתחלה');
  });
});

describe('firstOverlap', () => {
  it('finds overlapping items in any order, numbered as in the form', () => {
    expect(firstOverlap([
      { start: '2023-06-01', end: '2024-12-31' },
      { start: '2020-01-01', end: '2023-12-31' },
    ])).toEqual([1, 2]);
  });
  it('a shared single day is an overlap, back-to-back ranges are not', () => {
    expect(firstOverlap([{ start: '2020-01-01', end: '2020-06-30' }, { start: '2020-06-30', end: '2020-12-31' }])).toEqual([1, 2]);
    expect(firstOverlap([{ start: '2020-01-01', end: '2020-06-30' }, { start: '2020-07-01', end: '2020-12-31' }])).toBeUndefined();
  });
  it('finds an item contained in an earlier long one', () => {
    expect(firstOverlap([
      { start: '2010-01-01', end: '2020-12-31' },
      { start: '2021-01-01', end: '2021-12-31' },
      { start: '2015-01-01', end: '2015-02-01' },
    ])).toEqual([1, 3]);
  });
  it('skips items with missing or reversed dates', () => {
    expect(firstOverlap([{ start: '2020-01-01' }, { start: '2020-01-01', end: '2020-12-31' }])).toBeUndefined();
    expect(firstOverlap([{ start: '2021-01-01', end: '2020-01-01' }, { start: '2020-06-01', end: '2020-12-31' }])).toBeUndefined();
  });
});

describe('firstUncovered', () => {
  const period = [{ start: '2020-01-01', end: '2020-12-31' }];
  it('covered by back-to-back items', () => {
    expect(firstUncovered(period, [{ start: '2019-01-01', end: '2020-06-30' }, { start: '2020-07-01', end: '2021-01-31' }])).toBeUndefined();
  });
  it('reports a gap in the middle, at the start and at the end', () => {
    expect(firstUncovered(period, [{ start: '2020-01-01', end: '2020-03-31' }, { start: '2020-05-01', end: '2020-12-31' }]))
      .toBe('מ-01.04.2020 עד 30.04.2020');
    expect(firstUncovered(period, [{ start: '2020-03-01', end: '2020-12-31' }])).toBe('מ-01.01.2020 עד 29.02.2020');
    expect(firstUncovered(period, [{ start: '2020-01-01', end: '2020-11-30' }])).toBe('מ-01.12.2020 עד 31.12.2020');
  });
  it('nothing covering at all', () => {
    expect(firstUncovered(period, [])).toBe('מ-01.01.2020 עד 31.12.2020');
  });
  it('ignores periods without valid dates', () => {
    expect(firstUncovered([{ start: '2020-01-01' }], [])).toBeUndefined();
  });
});

describe('field parsers and checks', () => {
  it('parses numbers out of pasted text', () => {
    expect(parseInteger('שנת 1985')).toBe(1985);
    expect(parseDecimal('₪ 5,000.50')).toBe(5000.5);
    expect(parseDecimal('-3')).toBe(-3);
    // Emptying the field really empties it (it used to bring the old year back)
    expect(parseInteger('')).toBe('');
    expect(parseDecimal('')).toBe('');
    expect(parseInteger('abc')).toBeNaN();
  });
  it('salary amount', () => {
    expect(salaryAmountError('')).toBe('יש להזין סכום');
    expect(salaryAmountError('0')).toBe('יש להזין סכום');
    expect(salaryAmountError('-5')).toBe('סכום שלילי');
    expect(salaryAmountError('35.5')).toBeUndefined();
  });
  it('Israeli ID check digit', () => {
    expect(israeliIdWarning('000000018')).toBeUndefined();
    expect(israeliIdWarning('123456789')).toBe('ספרת ביקורת שגויה');
    expect(israeliIdWarning('12a')).toBe('מספר ת״ז לא תקין');
  });
});

describe('filingBeforeEndError', () => {
  const base = { employment_periods: [{ start: '2017-01-01', end: '2024-12-31' }] } as unknown as Parameters<typeof filingBeforeEndError>[0];
  it('warns when the claim is filed before work ended', () => {
    expect(filingBeforeEndError({ ...base, filing_date: '2020-06-01' })).toBe('לפני סיום העבודה (31.12.2024)');
  });
  it('silent on or after the last day, or without a filing date', () => {
    expect(filingBeforeEndError({ ...base, filing_date: '2024-12-31' })).toBeUndefined();
    expect(filingBeforeEndError({ ...base, filing_date: '2025-03-01' })).toBeUndefined();
    expect(filingBeforeEndError(base)).toBeUndefined();
  });
});

describe('birth year and workers under 18', () => {
  const form = (birth_year: number, start = '2020-01-15', birth_date?: string) => ({
    personal_details: { birth_year, birth_date }, employment_periods: [{ start, end: '2023-01-01' }],
  }) as unknown as SSOTInput;
  it('accepts a worker who started under 18, refuses a birth year that is not before the start', () => {
    expect(birthYearError(form(2006))).toBeUndefined();
    expect(birthYearError(form(2020))).toBe('צריכה להיות לפני תחילת העבודה');
    expect(birthYearError(form(1919))).toBe('שנה מוקדמת מדי');
  });
  it('gives the age at the first start: by 1 January without a full date, by the date with one', () => {
    expect(minorAgeAtStart(form(2006))).toBe(14);
    expect(minorAgeAtStart(form(2006, '2020-01-15', '2006-06-01'))).toBe(13);
    expect(minorAgeAtStart(form(2006, '2020-01-15', '2006-01-15'))).toBe(14);
    expect(minorAgeAtStart(form(2002))).toBeUndefined();
    expect(minorAgeAtStart(form(2002, '2020-01-15', '2002-01-16'))).toBe(17);
    expect(minorAgeAtStart(form(1980))).toBeUndefined();
  });
  it('asks for the full date only when the worker may have been under 18', () => {
    expect(asksBirthDate(form(2006))).toBe(true);
    expect(asksBirthDate(form(2002))).toBe(true);
    expect(asksBirthDate(form(2001))).toBe(false);
    expect(asksBirthDate(form(2001, '2020-01-15', '2001-05-05'))).toBe(true);
  });
});
