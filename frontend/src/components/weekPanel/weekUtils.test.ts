import { describe, expect, it } from 'vitest';
import type { PatternLevelC, ShiftEntry } from '../../types';
import { nightMeetsDay, overlappingDays } from './weekUtils';

const shift = (start: string, end: string, anchor?: 'starts_here' | 'ends_here'): ShiftEntry =>
  ({ start_time: `${start}:00`, end_time: `${end}:00`, break_minutes: 0, anchor });

describe('overlappingDays', () => {
  const week = (days: Record<number, ShiftEntry[]>) => (d: number) => days[d] ?? [];

  it('a night shift that ends after the next day started, seen from both days', () => {
    const w = week({ 1: [shift('22:00', '08:00')], 2: [shift('07:00', '16:00')] });
    expect(overlappingDays(1, w, true)).toEqual([2]);
    expect(overlappingDays(2, w, true)).toEqual([1]);
  });

  it('a shift that ends when the next one starts does not overlap', () => {
    const w = week({ 1: [shift('22:00', '07:00')], 2: [shift('07:00', '16:00')] });
    expect(overlappingDays(1, w, true)).toEqual([]);
  });

  it('a night entered on the day it ends', () => {
    const w = week({ 1: [shift('14:00', '23:00')], 2: [shift('22:00', '06:00', 'ends_here')] });
    expect(overlappingDays(2, w, true)).toEqual([1]);
  });

  it('Saturday night meets Sunday only in a week that repeats itself', () => {
    const w = week({ 6: [shift('22:00', '08:00')], 0: [shift('07:00', '16:00')] });
    expect(overlappingDays(6, w, true)).toEqual([0]);
    expect(overlappingDays(6, w, false)).toEqual([]);
  });
});

describe('nightMeetsDay', () => {
  const level = (hours: number, dayCount = 4): PatternLevelC => ({
    night_placement: 'average',
    day_types: [
      { type_id: 'regular', count: dayCount, count_period: 'weekly', hours: 9, break_minutes: 0 },
      { type_id: 'night', count: 1, count_period: 'weekly', hours, break_minutes: 0 },
    ],
  });

  it('a night of more than 9 hours lasts beyond 07:00', () => {
    expect(nightMeetsDay(level(9))).toBe(false);
    expect(nightMeetsDay(level(10))).toBe(true);
    expect(nightMeetsDay(level(10, 0))).toBe(false);
  });
});
