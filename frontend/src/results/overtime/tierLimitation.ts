import type { PartialMonth, ShiftData } from '../types';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { aggregateByTier } from './helpers';

export interface TierLimitationRow {
  key: string;
  tier: string;
  ratePct: number;
  fullHour: boolean;
  color: string;
  hoursBefore: number;
  amountBefore: number;
  hoursAfter: number;
  amountAfter: number;
}

/**
 * Share of a shift inside the claim period: 0 before the window, 1 inside it,
 * the SSOT fraction for a month cut by the window start.
 */
export const shiftClaimShare = (
  shift: ShiftData,
  windowStart?: string,
  partialMonths?: PartialMonth[] | null,
): number => {
  const month: [number, number] = [Number(shift.assigned_day.slice(0, 4)), Number(shift.assigned_day.slice(5, 7))];
  const status = monthClaimStatus(month, windowStart);
  if (status === 'excluded') return 0;
  if (status === 'claimable') return 1;
  return findPartialMonth(partialMonths, month)?.fraction ?? 1;
};

/** Hours and amounts per tier, for the whole employment and for the claim period only. */
export const tierLimitationRows = (
  shifts: ShiftData[],
  windowStart?: string,
  partialMonths?: PartialMonth[] | null,
): TierLimitationRow[] => {
  const before = aggregateByTier(shifts);
  const after = new Map<string, { hours: number; amount: number }>();
  for (const shift of shifts) {
    const share = shiftClaimShare(shift, windowStart, partialMonths);
    if (share === 0) continue;
    for (const tier of aggregateByTier([shift])) {
      const acc = after.get(tier.key) ?? { hours: 0, amount: 0 };
      acc.hours += tier.hours * share;
      acc.amount += tier.amount * share;
      after.set(tier.key, acc);
    }
  }
  return before.map((t) => ({
    key: t.key,
    tier: t.tier,
    ratePct: t.ratePct,
    fullHour: t.fullHour,
    color: t.color,
    hoursBefore: t.hours,
    amountBefore: t.amount,
    hoursAfter: after.get(t.key)?.hours ?? 0,
    amountAfter: after.get(t.key)?.amount ?? 0,
  }));
};

