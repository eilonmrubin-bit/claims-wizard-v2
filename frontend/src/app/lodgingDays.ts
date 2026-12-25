import type { WorkPattern } from '../types';

/** The most work days a pattern has in `weeks` weeks in a row: how many nights a lodging cycle can
 *  hold. A cyclic pattern's days are in its own weeks, not in the pattern's work_days. */
export function mostWorkDays(pattern: WorkPattern, weeks: number): number {
  if (pattern.pattern_type === 'statistical') return 7 * weeks; // days are given as averages: no weekly limit
  if (pattern.pattern_type !== 'cyclic' || !pattern.level_b?.cycle.length) {
    return (pattern.work_days?.length || 5) * weeks;
  }
  const days = pattern.level_b.cycle.flatMap((w) => Array<number>(w.repeats || 1).fill(w.work_days.length));
  const from = (start: number) => Array.from({ length: weeks }, (_, i) => days[(start + i) % days.length])
    .reduce((a, b) => a + b, 0);
  return Math.max(...days.map((_, i) => from(i)));
}
