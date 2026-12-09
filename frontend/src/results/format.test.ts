import { describe, expect, it } from 'vitest';
import { countText, formatDate, formatDurationDisplay, formatNumber, isoDayOfWeek, roundForDisplay } from './format';

describe('roundForDisplay', () => {
  it('rounds half away from zero on the printed value (no float drift)', () => {
    expect(roundForDisplay(1.005)).toBe(1.01);
    expect(roundForDisplay(-1.005)).toBe(-1.01);
    expect(roundForDisplay(207900.2098)).toBe(207900.21);
    expect(roundForDisplay(2.5, 0)).toBe(3);
  });
});

describe('formatNumber', () => {
  it('thousands separators and fixed decimals', () => {
    expect(formatNumber(1234567.891)).toBe('1,234,567.89');
    expect(formatNumber(129, 0)).toBe('129');
    expect(formatNumber(undefined)).toBe('0');
  });
});

describe('dates', () => {
  it('ISO to DD.MM.YYYY without time zone shifts', () => {
    expect(formatDate('2024-02-29')).toBe('29.02.2024');
    expect(formatDate(undefined)).toBe('-');
    expect(isoDayOfWeek('2026-12-09')).toBe(3);
  });
  it('duration text gets a hyphen after ו before a number', () => {
    expect(formatDurationDisplay('3 שנים ו6 חודשים')).toBe('3 שנים ו-6 חודשים');
  });
});

describe('countText', () => {
  it('singular form for one', () => {
    expect(countText(1, 'משמרת אחת', 'משמרות')).toBe('משמרת אחת');
    expect(countText(4, 'משמרת אחת', 'משמרות')).toBe('4 משמרות');
  });
});
