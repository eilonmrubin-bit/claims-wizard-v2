import { describe, expect, it } from 'vitest';
import type { ShiftData } from '../types';
import { tierLimitationRows } from './tierLimitation';

const shift = (day: string, hours125: number, amount: number): ShiftData => ({
  assigned_day: day,
  pricing_breakdown: [{ tier: 1, in_rest: false, hours: hours125, claim_amount: amount }],
} as unknown as ShiftData);

describe('tierLimitationRows', () => {
  const shifts = [shift('2017-10-10', 2, 20), shift('2017-11-20', 2, 20), shift('2017-12-05', 2, 20)];

  it('keeps everything when there is no window', () => {
    const [row] = tierLimitationRows(shifts);
    expect(row).toMatchObject({ tier: '125%', hoursBefore: 6, amountBefore: 60, hoursAfter: 6, amountAfter: 60 });
  });

  it('drops months before the window and scales the cut month by the SSOT fraction', () => {
    const partial = [{ month: [2017, 11] as [number, number], full_amount: 20, fraction: 0.25, claimable_amount: 5 }];
    const [row] = tierLimitationRows(shifts, '2017-11-23', partial);
    expect(row.hoursBefore).toBe(6);
    expect(row.amountBefore).toBe(60);
    expect(row.hoursAfter).toBeCloseTo(2.5);
    expect(row.amountAfter).toBeCloseTo(25);
  });
});
