import { describe, expect, it } from 'vitest';
import { monthsNumber, weightText } from './monthlyHours';

const row = (employed: number, days: number, share = 1) => ({
  month: [2022, 1] as [number, number], employed_days: employed, days_in_month: days, claim_share: share,
  weight: (employed / days) * share, regular_hours: 0, ot_hours: 0, total_hours: 0,
});

describe('weightText', () => {
  it('partial month by employed days', () => {
    expect(weightText(row(20, 31))).toBe('20 ÷ 31');
  });
  it('month cut by limitation adds its share', () => {
    expect(weightText(row(31, 31, 0.5))).toBe('31 ÷ 31 × 50.0%');
  });
});

describe('monthsNumber', () => {
  it('whole months without decimals, partial months with three', () => {
    expect(monthsNumber(52)).toBe('52');
    expect(monthsNumber(51.516129)).toBe('51.516');
  });
});
