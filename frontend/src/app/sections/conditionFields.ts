// Per-case conditions read from right_specific_inputs (user decisions 17.12.2026):
// pension.insured_at_start, near_year_dismissal.recreation, industry.employer_size.
import type { SSOTInput as FormData } from '../../types';

type Rsi = Record<string, Record<string, unknown>>;

export const rsiValue = (fd: FormData, group: string, key: string): unknown =>
  (fd.right_specific_inputs as Rsi | undefined)?.[group]?.[key];

export const withRsi = (fd: FormData, group: string, key: string, value: unknown): Rsi => ({
  ...(fd.right_specific_inputs as Rsi),
  [group]: { ...((fd.right_specific_inputs as Rsi | undefined)?.[group] || {}), [key]: value },
});

// The general pension order's 6-month waiting period applies (industry orders without a
// pension clause or worse than the general order). Metal with more than 20 workers has the
// industry pension order 2006: from the first month, no waiting (user, 20.12.2026)
export const pensionWaitingApplies = (fd: FormData): boolean =>
  ['general', 'halls', 'wood', 'wood_large'].includes(fd.industry);

const addMonths = (iso: string, months: number): Date => {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1 + months, d));
};

// Fired after 11 months or more but less than a whole year
export const nearYearDismissal = (fd: FormData): boolean => {
  if (fd.termination_reason !== 'fired') return false;
  const ps = (fd.employment_periods || []).filter((p) => p.start && p.end);
  if (!ps.length) return false;
  const start = ps.map((p) => p.start).sort()[0];
  const end = new Date(`${ps.map((p) => p.end).sort().slice(-1)[0]}T00:00:00Z`);
  const plusDay = new Date(end.getTime() + 86400000);
  return plusDay >= addMonths(start, 11) && plusDay < addMonths(start, 12);
};
