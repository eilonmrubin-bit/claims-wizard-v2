import { describe, expect, it } from 'vitest';
import type { WorkPattern } from '../types';
import { mostWorkDays } from './lodgingDays';

const pattern = (p: Partial<WorkPattern>) => ({ id: 'wp1', start: '2024-01-01', end: '2024-12-31', work_days: [], ...p }) as WorkPattern;
const week = (n: number, repeats = 1) => ({ work_days: Array.from({ length: n }, (_, i) => i), per_day: {}, repeats });

describe('mostWorkDays', () => {
  it('a weekly pattern: its days times the weeks', () => {
    expect(mostWorkDays(pattern({ work_days: [0, 1, 2, 3, 4, 5] }), 2)).toBe(12);
  });
  it('a cyclic pattern: the days of its own weeks, not 5 a week', () => {
    const p = pattern({ pattern_type: 'cyclic', level_b: { cycle: [week(6), week(5)], cycle_length: 2 } });
    expect(mostWorkDays(p, 2)).toBe(11);
    expect(mostWorkDays(p, 1)).toBe(6);
  });
  it('a cyclic pattern with repeated weeks', () => {
    const p = pattern({ pattern_type: 'cyclic', level_b: { cycle: [week(6, 3), week(0)], cycle_length: 4 } });
    expect(mostWorkDays(p, 4)).toBe(18);
    expect(mostWorkDays(p, 2)).toBe(12);
  });
  it('a statistical pattern has no weekly limit', () => {
    expect(mostWorkDays(pattern({ pattern_type: 'statistical' }), 1)).toBe(7);
  });
});
