import { describe, expect, it } from 'vitest';
import { createEmptyInput } from './helpers';
import { attachedDates, settleSnaps } from './snapDates';
import type { LodgingPeriod, SSOTInput, WorkPattern } from '../types';

const E1 = { id: 'e1', start: '2020-01-01', end: '2020-12-31' };
const E2 = { id: 'e2', start: '2021-03-01', end: '2022-12-31' };
const pattern = (start: string, end: string, snap_ids?: string[]): WorkPattern => ({
  id: 'p1', start, end, work_days: [0], default_shifts: [], default_breaks: [], snap_ids,
});
const lodging = (snap_to: LodgingPeriod['snap_to'], snap_ref_id: string): LodgingPeriod => ({
  id: 'l1', start: '2020-01-01', end: '2020-12-31', snap_to, snap_ref_id, pattern_type: 'weekly', cycle_weeks: 1, visit_groups: [],
});
const form = (patch: Partial<SSOTInput>): SSOTInput => ({ ...createEmptyInput(), employment_periods: [E1, E2], ...patch });
const edit = (input: SSOTInput, patch: Partial<SSOTInput>) => settleSnaps(input, { ...input, ...patch });
const dates = (i: { start: string | null; end: string | null }) => [i.start, i.end];

describe('attached dates', () => {
  it('move with the employment period', () => {
    const input = form({ work_patterns: [pattern('2020-01-01', '2020-12-31', ['e1'])] });
    const next = edit(input, { employment_periods: [{ ...E1, end: '2020-10-31' }, E2] });
    expect(dates(next.work_patterns[0])).toEqual(['2020-01-01', '2020-10-31']);
  });

  it('a date typed by hand stays, and the other one still moves', () => {
    const input = form({ work_patterns: [pattern('2020-01-01', '2020-12-31', ['e1'])] });
    const typed = edit(input, { work_patterns: [{ ...input.work_patterns[0], start: '2020-02-01' }] });
    expect(attachedDates(typed.work_patterns[0], typed)).toEqual({ start: false, end: true });
    const next = edit(typed, { employment_periods: [{ ...E1, start: '2019-06-01', end: '2020-10-31' }, E2] });
    expect(dates(next.work_patterns[0])).toEqual(['2020-02-01', '2020-10-31']);
  });

  it('several periods: first start to last end, and a deleted period leaves', () => {
    const input = form({ work_patterns: [pattern('2020-01-01', '2022-12-31', ['e1', 'e2'])] });
    const next = edit(input, { employment_periods: [E1] });
    expect(next.work_patterns[0]).toMatchObject({ end: '2020-12-31', snap_ids: ['e1'] });
    const none = edit(next, { employment_periods: [] });
    expect(dates(none.work_patterns[0])).toEqual(['2020-01-01', '2020-12-31']);
    expect(none.work_patterns[0].snap_ids).toBeUndefined();
  });

  it('a date cleared and typed again in the period comes back to the pattern', () => {
    const input = form({ work_patterns: [pattern('2020-01-01', '2020-12-31', ['e1'])] });
    const cleared = edit(input, { employment_periods: [{ ...E1, end: '' }, E2] });
    const next = edit(cleared, { employment_periods: [{ ...E1, end: '2020-11-30' }, E2] });
    expect(dates(next.work_patterns[0])).toEqual(['2020-01-01', '2020-11-30']);
  });

  it('lodging follows a period, or a pattern that follows a period', () => {
    const change = { employment_periods: [{ ...E1, end: '2020-10-31' }, E2] };
    for (const l of [lodging('employment_period', 'e1'), lodging('work_pattern', 'p1')]) {
      const input = form({ work_patterns: [pattern('2020-01-01', '2020-12-31', ['e1'])], lodging_input: { periods: [l] } });
      expect(edit(input, change).lodging_input!.periods[0].end).toBe('2020-10-31');
    }
  });

  it('nothing moves without a link, or by an unrelated edit', () => {
    const input = form({ work_patterns: [pattern('2020-01-01', '2020-12-31')], lodging_input: { periods: [] } });
    const next = edit(input, { employment_periods: [{ ...E1, end: '2020-10-31' }, E2] });
    expect(next.work_patterns).toBe(input.work_patterns);
    expect(next.lodging_input).toBe(input.lodging_input);
  });
});
