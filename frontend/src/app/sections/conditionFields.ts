// Per-case conditions read from right_specific_inputs (user decisions 17.12.2026):
// pension.insured_at_start, near_year_dismissal.recreation, industry.employer_size, industry.shift_work.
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

const DAY = 86400000;

const parse = (iso: string): number => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`);

// Clamps the day to the target month's length, like the server's add_months
const addMonths = (t: number, months: number): number => {
  const d = new Date(t);
  const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + months + 1, 0)).getUTCDate();
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + months, Math.min(d.getUTCDate(), last));
};

// Fired after 11 months or more (employed days ÷ 30) but less than a whole year, in the last
// continuous employment: a break of more than 6 months starts a new one, a shorter break counts
// for nothing. The same rule as is_near_year in the server (recreation/SKILL.md)
export const nearYearDismissal = (fd: FormData): boolean => {
  if (fd.termination_reason !== 'fired') return false;
  const periods = (fd.employment_periods || [])
    .filter((p) => p.start && p.end)
    .map((p) => ({ start: parse(p.start), end: parse(p.end) }))
    .sort((a, b) => a.start - b.start);
  if (!periods.length) return false;
  let start = periods[0].start;
  let days = 0;
  let lastEnd: number | null = null;
  for (const p of periods) {
    if (lastEnd !== null && p.start > addMonths(lastEnd + DAY, 6)) {
      start = p.start;
      days = 0;
    }
    days += Math.round((p.end - p.start) / DAY) + 1;
    lastEnd = Math.max(lastEnd ?? p.end, p.end);
  }
  return days >= 330 && days < Math.round((addMonths(start, 12) - start) / DAY);
};
