import { describe, expect, it } from 'vitest';
import { applyAttendance, applyPayslipTiers } from './applyProposal';
import type { SalaryTier, SSOTInput, WorkPattern } from '../../types';

const form = (over: Partial<SSOTInput> = {}) => ({
  employment_periods: [], work_patterns: [], salary_tiers: [], ...over,
}) as unknown as SSOTInput;

const docPattern = (start: string, end: string, file = 'a.xlsx'): WorkPattern => ({
  id: `doc-${start}`, start, end, work_days: [0, 1, 2, 3, 4, 5, 6], default_shifts: [], default_breaks: [],
  daily_overrides: {}, source: { kind: 'attendance', file_name: file, days: 0 },
});

describe('applying an attendance report', () => {
  it('adds the patterns and an employment period when there is none', () => {
    const r = applyAttendance(form(), 'a.xlsx', [docPattern('2024-01-01', '2024-01-31')], { start: '2024-01-01', end: '2024-01-31' });
    expect(r.blocked).toBeUndefined();
    expect(r.patch?.work_patterns).toHaveLength(1);
    expect(r.patch?.employment_periods?.[0].start).toBe('2024-01-01');
  });

  it('a manual pattern that overlaps blocks, nothing is cut', () => {
    const manual = { ...docPattern('2023-06-01', '2024-01-10'), source: undefined, id: 'm' };
    const r = applyAttendance(form({ work_patterns: [manual] }), 'a.xlsx', [docPattern('2024-01-01', '2024-01-31')], { start: '2024-01-01', end: '2024-01-31' });
    expect(r.patch).toBeUndefined();
    expect(r.blocked).toContain('דפוס עבודה 1');
  });

  it('re-applying the same file replaces its earlier patterns; an existing period stays', () => {
    const f = form({
      work_patterns: [docPattern('2024-01-01', '2024-01-31')],
      employment_periods: [{ id: 'e', start: '2023-01-01', end: '2024-12-31' }],
    });
    const r = applyAttendance(f, 'a.xlsx', [docPattern('2024-01-01', '2024-02-29')], { start: '2024-01-01', end: '2024-02-29' });
    expect(r.patch?.work_patterns?.map((p) => p.end)).toEqual(['2024-02-29']);
    expect(r.patch?.employment_periods).toBeUndefined();
  });
});

describe('applying payslip tiers', () => {
  const tier = (start: string, end: string, kind?: 'payslips'): SalaryTier => ({
    id: start, start, end, amount: '30', type: 'hourly', net_or_gross: 'gross', source: kind ? { kind, months: 1 } : undefined,
  });
  it('replaces earlier payslip tiers, blocks on an overlapping manual tier', () => {
    const ok = applyPayslipTiers(form({ salary_tiers: [tier('2023-01-01', '2023-01-31', 'payslips')] }), [tier('2023-01-01', '2023-03-31')]);
    expect(ok.patch?.salary_tiers).toHaveLength(1);
    const bad = applyPayslipTiers(form({ salary_tiers: [tier('2023-02-01', '2023-02-28')] }), [tier('2023-01-01', '2023-03-31')]);
    expect(bad.blocked).toContain('מדרגת שכר 1');
  });
});
