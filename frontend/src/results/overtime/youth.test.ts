import { describe, expect, it } from 'vitest';
import type { ShiftData } from '../types';
import { thresholdReasonText, youthNote } from './helpers';

const sh = (day: string, reason: string): ShiftData =>
  ({ date: day, assigned_day: day, threshold_reason: reason }) as unknown as ShiftData;

describe('overtime under 18', () => {
  it('says until when, and how many shifts', () => {
    const note = youthNote([sh('2024-03-10', '5-day week + under 18'), sh('2024-03-11', 'eve of rest + under 18'), sh('2024-03-12', '5-day week')]);
    expect(note).toContain('2 משמרות (עד 11.03.2024)');
    expect(note).toContain('40 שעות בשבוע');
  });
  it('nothing for an adult', () => expect(youthNote([sh('2024-03-12', '5-day week')])).toBe(''));
  it('all the shifts', () => expect(youthNote([sh('2024-03-10', '5-day week + under 18')])).toMatch(/^בכל המשמרות/));
  it('the reason is in Hebrew', () =>
    expect(thresholdReasonText(sh('2024-03-10', '5-day week + under 18'))).toBe('שבוע 5 ימים + עובד מתחת לגיל 18'));
});
