/** The half-yearly Nevo review reminder: from the date in LEGAL_TEXT.md, with a week's snooze. */
import { describe, expect, it } from 'vitest';
import { LEGAL_TEXT } from './legalText';
import { reviewDue, snoozeUntil } from './legalReview';

const NEXT = '2027-01-01';

describe('legal review reminder', () => {
  it('the file names 1 January or 1 July', () => {
    expect(LEGAL_TEXT.nextReview).toMatch(/^\d{4}-(01|07)-01$/);
  });
  it('appears from the date itself, not the day before', () => {
    expect(reviewDue(new Date(2026, 11, 31), null, NEXT)).toBe(false);
    expect(reviewDue(new Date(2027, 0, 1), null, NEXT)).toBe(true);
    expect(reviewDue(new Date(2027, 4, 9), null, NEXT)).toBe(true);
  });
  it('a snooze hides it for seven days, across a month end', () => {
    const until = snoozeUntil(new Date(2027, 0, 28));
    expect(until).toBe('2027-02-04');
    expect(reviewDue(new Date(2027, 1, 3), until, NEXT)).toBe(false);
    expect(reviewDue(new Date(2027, 1, 4), until, NEXT)).toBe(true);
  });
});
