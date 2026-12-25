import { describe, expect, it } from 'vitest';
import { endingShiftsToTheWeekBefore } from './calcRequest';
import { convertPerDayForBackend } from './helpers';
import type { ShiftEntry, WeekPattern } from '../types';

const shift = (start: string, end: string, anchor?: 'ends_here'): ShiftEntry =>
  ({ start_time: start, end_time: end, break_minutes: 0, ...(anchor ? { anchor } : {}) });
const week = (per_day: WeekPattern['per_day'], repeats = 1): WeekPattern =>
  ({ work_days: Object.keys(per_day).map(Number), per_day, repeats });
const saturdays = (weeks: WeekPattern[]) => weeks.map((w) => (w.per_day[6]?.shifts || []).map((s) => s.start_time));

describe('a shift that ends on Sunday, in a cyclic pattern', () => {
  it('moves to the Saturday of the week before', () => {
    const cycle = [week({ 0: { shifts: [shift('22:00', '06:00', 'ends_here')] } }), week({ 2: { shifts: [shift('08:00', '16:00')] } })];
    const out = endingShiftsToTheWeekBefore(cycle, [], []);
    expect(saturdays(out)).toEqual([[], ['22:00']]);
    expect(out[0].per_day[0].shifts).toEqual([]);
  });
  it('a week that repeats: each time to the one before it', () => {
    const cycle = [week({ 0: { shifts: [shift('22:00', '06:00', 'ends_here')] } }, 2), week({})];
    expect(saturdays(endingShiftsToTheWeekBefore(cycle, [], []))).toEqual([['22:00'], [], ['22:00']]);
  });
  it('a Saturday by the default shifts keeps them', () => {
    const cycle = [week({ 0: { shifts: [shift('22:00', '06:00', 'ends_here')] } }), { work_days: [6], per_day: {} }];
    const out = endingShiftsToTheWeekBefore(cycle, [{ start_time: '08:00', end_time: '12:00' }], []);
    expect(saturdays(out)[1]).toEqual(['08:00', '22:00']);
  });
});

describe('a 24-hour shift marked as ending on the day', () => {
  it('starts on the day before', () => {
    const out = convertPerDayForBackend({ 3: { shifts: [shift('08:00', '08:00', 'ends_here')] } }, [3]);
    expect(out.work_days).toEqual([2]);
  });
});
