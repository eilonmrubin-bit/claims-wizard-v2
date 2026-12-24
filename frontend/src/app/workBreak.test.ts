import { describe, expect, it } from 'vitest';
import { createEmptyInput } from './helpers';
import { planWorkBreak } from './workBreak';
import type { WorkBreakPlan } from './workBreak';
import type { SSOTInput, WorkPattern } from '../types';

const pattern = (id: string, start: string, end: string): WorkPattern => ({
  id, start, end, pattern_type: 'weekly_simple', work_days: [0, 1], default_shifts: [], default_breaks: [],
  per_day: { 0: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 30 }] } },
});
const form = (patch: Partial<SSOTInput> = {}): SSOTInput => ({
  ...createEmptyInput(),
  employment_periods: [{ id: 'e1', start: '2019-01-01', end: '2021-12-31' }],
  work_patterns: [pattern('p1', '2019-01-01', '2021-12-31')],
  ...patch,
});
const dates = (items: { start: string | null; end: string | null }[]) => items.map((i) => [i.start, i.end]);
const plan = (input: SSOTInput, from: string, to: string) => {
  const p = planWorkBreak(input, from, to);
  if ('error' in p) throw new Error(p.error);
  return p as WorkBreakPlan;
};

describe('planWorkBreak', () => {
  it('splits the employment period and the pattern, with the same hours and separate ids', () => {
    const input = form();
    const p = plan(input, '2020-03-01', '2020-05-31');
    const expected = [['2019-01-01', '2020-02-29'], ['2020-06-01', '2021-12-31']];
    expect(dates(p.employment_periods)).toEqual(expected);
    expect(dates(p.work_patterns)).toEqual(expected);
    const [a, b] = p.work_patterns;
    expect(b.per_day).toEqual(a.per_day);
    expect(b.per_day).not.toBe(a.per_day);
    expect(b.id).not.toBe(a.id);
    expect(p.employment_periods[1].id).not.toBe('e1');
    expect(p.lodging_periods).toBeNull();
    expect(input.work_patterns).toHaveLength(1);
  });

  it('a break across two patterns shortens both and splits neither', () => {
    const p = plan(form({
      work_patterns: [pattern('p1', '2019-01-01', '2020-03-31'), pattern('p2', '2020-04-01', '2021-12-31')],
    }), '2020-03-01', '2020-05-31');
    expect(dates(p.work_patterns)).toEqual([['2019-01-01', '2020-02-29'], ['2020-06-01', '2021-12-31']]);
    expect(p.work_patterns.map((x) => x.id)).toEqual(['p1', 'p2']);
  });

  it('says so when a pattern lies wholly inside the break and is removed', () => {
    const p = plan(form({
      work_patterns: [pattern('p1', '2019-01-01', '2020-03-14'), pattern('p2', '2020-03-15', '2020-04-15'), pattern('p3', '2020-04-16', '2021-12-31')],
    }), '2020-03-01', '2020-05-31');
    expect(p.work_patterns.map((x) => x.id)).toEqual(['p1', 'p3']);
    expect(p.lines).toContain('דפוס עבודה 2 כולו בתוך ההפסקה ולכן יימחק.');
  });

  it('splits lodging, so no nights are counted in the break', () => {
    const p = plan(form({
      lodging_input: { periods: [{ id: 'l1', start: '2019-01-01', end: '2021-12-31', snap_to: null, snap_ref_id: null, pattern_type: 'monthly', cycle_weeks: 1, visit_groups: [{ id: 'g', nights_per_visit: 20, count: 1 }] }] },
    }), '2020-03-01', '2020-05-31');
    expect(dates(p.lodging_periods!)).toEqual([['2019-01-01', '2020-02-29'], ['2020-06-01', '2021-12-31']]);
  });

  it('refuses a break that is not in the middle of one employment period', () => {
    for (const [from, to] of [['2019-01-01', '2019-02-01'], ['2021-12-01', '2021-12-31'], ['2022-02-01', '2022-03-01'], ['2020-05-01', '2020-04-01'], ['', '2020-04-01']]) {
      expect(planWorkBreak(form(), from, to)).toHaveProperty('error');
    }
    expect(planWorkBreak(form({ employment_periods: [] }), '2020-03-01', '2020-05-31')).toHaveProperty('error');
  });

  it('attached dates: each part follows its own side, and the salary tier stays whole and follows both', () => {
    const p = plan(form({
      work_patterns: [{ ...pattern('p1', '2019-01-01', '2021-12-31'), snap_ids: ['e1'] }],
      salary_tiers: [{ id: 's1', start: '2019-01-01', end: '2021-12-31', amount: '45', type: 'hourly', net_or_gross: 'gross', snap_ids: ['e1'] }],
      lodging_input: { periods: [{ id: 'l1', start: '2019-01-01', end: '2021-12-31', snap_to: 'work_pattern', snap_ref_id: 'p1', pattern_type: 'weekly', cycle_weeks: 1, visit_groups: [] }] },
    }), '2020-03-01', '2020-05-31');
    const [e1, e2] = p.employment_periods.map((e) => e.id);
    expect(p.work_patterns.map((w) => w.snap_ids)).toEqual([[e1], [e2]]);
    expect(p.lodging_periods!.map((l) => l.snap_ref_id)).toEqual(p.work_patterns.map((w) => w.id));
    expect(p.salary_tiers).toMatchObject([{ start: '2019-01-01', end: '2021-12-31', snap_ids: [e1, e2] }]);
  });
});
