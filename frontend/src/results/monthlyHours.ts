import type { MonthlyHoursRow } from './types';
import { formatNumber } from './format';

/** A month's weight in the monthly average: "16 ÷ 31", or "16 ÷ 31 × 45.0%" in a month cut by limitation */
export const weightText = (r: MonthlyHoursRow): string => {
  const base = `${r.employed_days} ÷ ${r.days_in_month}`;
  return r.claim_share < 0.999999 ? `${base} × ${formatNumber(r.claim_share * 100, 1)}%` : base;
};

/** The sum of the months' weights: "52", or "51.516" when some months are partial */
export const monthsNumber = (weight: number): string =>
  formatNumber(weight, Math.abs(weight - Math.round(weight)) < 0.0005 ? 0 : 3);
