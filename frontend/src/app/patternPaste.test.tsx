import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { createEmptyInput } from './helpers';
import { usePatternHandlers } from './usePatternHandlers';
import type { PatternHandlers } from './usePatternHandlers';
import type { SSOTInput, WorkPattern } from '../types';

vi.mock('antd', async (original) => ({ ...(await original<object>()), message: { success: vi.fn() } }));
afterEach(() => vi.clearAllMocks());

const pattern = (id: string, start: string, end: string, days: number[]): WorkPattern => ({
  id, start, end, pattern_type: 'weekly_simple', work_days: days, default_shifts: [], default_breaks: [], per_day: {},
});

/** Runs one action on a form and returns the patterns after it */
function after(formData: SSOTInput, action: (h: PatternHandlers) => void): WorkPattern[] {
  let result = formData.work_patterns;
  const seen: { handlers?: PatternHandlers } = {};
  const Probe = () => {
    const handlers = usePatternHandlers({
      formData, copiedWeek: null, setCopiedWeek: () => {},
      updateField: (key, value) => { if (key === 'work_patterns') result = value as WorkPattern[]; },
    });
    Object.assign(seen, { handlers });
    return null;
  };
  renderToStaticMarkup(<Probe />);
  action(seen.handlers!);
  return result;
}

const form = (work_patterns: WorkPattern[]): SSOTInput => ({
  ...createEmptyInput(), employment_periods: [{ id: 'e', start: '2020-01-01', end: '2020-12-31' }], work_patterns,
});

describe('copy and paste of a pattern', () => {
  const a = pattern('a', '2020-01-01', '2020-06-30', [0, 1, 2]);
  const b = pattern('b', '2020-07-01', '2020-12-31', [4]);

  it('pastes after the clicked pattern, on the days that have no pattern yet', () => {
    const next = after(form([a]), (h) => { h.copyPattern(0); h.pastePattern(0); });
    expect(next).toHaveLength(2);
    expect(next[1]).toMatchObject({ start: '2020-07-01', end: '2020-12-31', work_days: [0, 1, 2] });
    expect(next[1].id).not.toBe('a');
  });

  it('leaves the dates empty when the whole employment is covered', () => {
    const next = after(form([a, b]), (h) => { h.copyPattern(0); h.pastePattern(0); });
    expect(next.map((p) => p.work_days)).toEqual([[0, 1, 2], [0, 1, 2], [4]]);
    expect(next[1]).toMatchObject({ start: '', end: '' });
  });

  it('replaces the days and hours and keeps the target dates', () => {
    const next = after(form([a, b]), (h) => { h.copyPattern(0); h.replacePattern(1); });
    expect(next[1]).toEqual({ ...a, id: 'b', start: b.start, end: b.end });
  });
});
