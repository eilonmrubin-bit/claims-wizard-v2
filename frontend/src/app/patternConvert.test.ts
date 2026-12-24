import { describe, expect, it } from 'vitest';
import type { PatternLevelC, PerDayShifts, WorkPattern } from '../types';
import { cycleFromWeek, statisticsFromWeeks } from './patternConvert';

const day = (start: string, end: string, breakMinutes = 0): PerDayShifts =>
  ({ shifts: [{ start_time: `${start}:00`, end_time: `${end}:00`, break_minutes: breakMinutes }] });

const base: PatternLevelC = {
  day_types: [
    { type_id: 'regular', count: 5, count_period: 'weekly', hours: 9, break_minutes: 0 },
    { type_id: 'eve_of_rest', count: 0, count_period: 'weekly', hours: 6, break_minutes: 0 },
    { type_id: 'rest_day', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
    { type_id: 'night', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
  ],
  night_placement: 'average',
};

const pattern = (work_days: number[], per_day: Record<number, PerDayShifts>, rest: Partial<WorkPattern> = {}): WorkPattern => ({
  id: 'p', start: '', end: '', pattern_type: 'weekly_simple', work_days, per_day,
  default_shifts: [{ start_time: '08:00:00', end_time: '17:00:00' }], default_breaks: [], ...rest,
});

const kind = (c: PatternLevelC, id: string) => c.day_types.find((d) => d.type_id === id)!;

// UX audit 24.12.2026, finding 2: switching the pattern type replaced the entered hours with 07:00-16:00
describe('switching the pattern type keeps the entered hours', () => {
  it('cyclic: both weeks start as the entered week, separate copies', () => {
    const p = pattern([0, 1, 5], { 0: day('06:00', '18:00', 30), 1: day('06:00', '18:00', 30), 5: day('06:00', '13:00') });
    const { cycle, cycle_length } = cycleFromWeek(p);
    expect(cycle_length).toBe(2);
    expect(cycle[0].work_days).toEqual([0, 1, 5]);
    expect(cycle[1].per_day[0].shifts[0]).toMatchObject({ start_time: '06:00:00', end_time: '18:00:00', break_minutes: 30 });
    cycle[0].per_day[0].shifts[0].start_time = '09:00:00';
    expect(cycle[1].per_day[0].shifts[0].start_time).toBe('06:00:00');
    expect(p.per_day![0].shifts[0].start_time).toBe('06:00:00');
  });

  it('cyclic: a work day without hours of its own gets the pattern\'s default shift', () => {
    const { cycle } = cycleFromWeek(pattern([0, 1], { 0: day('06:00', '18:00') }));
    expect(cycle[0].per_day[1].shifts[0]).toMatchObject({ start_time: '08:00:00', end_time: '17:00:00' });
  });

  it('statistical: days of each kind with their average hours and break', () => {
    const week = {
      work_days: [0, 1, 2, 5, 6],
      per_day: { 0: day('06:00', '18:00', 30), 1: day('06:00', '18:00', 30), 2: day('06:00', '15:00', 0), 5: day('06:00', '13:00'), 6: day('08:00', '12:00') },
    };
    const c = statisticsFromWeeks([week], 'saturday', base);
    expect(kind(c, 'regular')).toMatchObject({ count: 3, count_period: 'weekly', hours: 11, break_minutes: 20 });
    expect(kind(c, 'eve_of_rest')).toMatchObject({ count: 1, hours: 7 });
    expect(kind(c, 'rest_day')).toMatchObject({ count: 1, hours: 4 });
    expect(kind(c, 'night').count).toBe(0);
  });

  it('statistical: the rest day follows the worker, and night shifts are counted as nights', () => {
    const week = { work_days: [0, 1, 6], per_day: { 0: day('07:00', '16:00'), 1: day('22:00', '06:00'), 6: day('07:00', '14:00') } };
    const c = statisticsFromWeeks([week], 'sunday', base);
    expect(kind(c, 'rest_day')).toMatchObject({ count: 1, hours: 9 });
    expect(kind(c, 'eve_of_rest')).toMatchObject({ count: 1, hours: 7 });
    expect(kind(c, 'night')).toMatchObject({ count: 1, hours: 8 });
    expect(kind(c, 'regular').count).toBe(0);
  });

  it('statistical: from a cycle, each week weighs as many times as it repeats', () => {
    const c = statisticsFromWeeks([
      { work_days: [0, 1, 2, 3, 4], per_day: Object.fromEntries([0, 1, 2, 3, 4].map((d) => [d, day('07:00', '17:00')])), repeats: 3 },
      { work_days: [0], per_day: { 0: day('07:00', '13:00') } },
    ], 'saturday', base);
    expect(kind(c, 'regular')).toMatchObject({ count: 4, hours: 9.75 });
  });

  it('statistical: with nothing entered the defaults stay', () => {
    expect(statisticsFromWeeks([{ work_days: [], per_day: {} }], 'saturday', base)).toEqual(base);
  });
});
