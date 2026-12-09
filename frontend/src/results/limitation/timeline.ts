// Date math for the limitation timeline. Dates are ISO strings (YYYY-MM-DD) handled as UTC days.

import type { TimelineWorkPeriod } from '../types';

export const DAY_MS = 86_400_000;

export const toDay = (iso: string): number => {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return Date.UTC(y, m - 1, d);
};

export const dayToDisplay = (t: number): string => {
  const d = new Date(t);
  return `${String(d.getUTCDate()).padStart(2, '0')}.${String(d.getUTCMonth() + 1).padStart(2, '0')}.${d.getUTCFullYear()}`;
};

/** Visible span: [start, end] inclusive days. RTL: start (oldest) is on the right. */
export interface Span {
  start: number;
  end: number;
}

/** Distance of a day boundary from the LEFT edge, in percent (left = newest). */
export const leftPct = (span: Span, boundary: number): number =>
  ((span.end + DAY_MS - boundary) / (span.end + DAY_MS - span.start)) * 100;

/** Absolute placement for an inclusive day range [s, e], clipped to the span. */
export const placeRange = (span: Span, s: number, e: number): { left: string; width: string } | null => {
  const from = Math.max(s, span.start);
  const to = Math.min(e, span.end);
  if (from > to) return null;
  const left = leftPct(span, to + DAY_MS);
  const width = leftPct(span, from) - left;
  return { left: `${left}%`, width: `${width}%` };
};

/** Effective periods are split by pattern/salary changes; join back-to-back ones into continuous employment. */
export const mergeWorkPeriods = (periods: TimelineWorkPeriod[]): Array<[number, number]> => {
  const sorted = periods
    .map((p): [number, number] => [toDay(p.start_date), toDay(p.end_date)])
    .sort((a, b) => a[0] - b[0]);
  const merged: Array<[number, number]> = [];
  for (const [s, e] of sorted) {
    const last = merged[merged.length - 1];
    if (last && s <= last[1] + DAY_MS) last[1] = Math.max(last[1], e);
    else merged.push([s, e]);
  }
  return merged;
};

/** Jan 1 of every year inside the span. */
export const yearTicks = (span: Span): number[] => {
  const ticks: number[] = [];
  const first = new Date(span.start).getUTCFullYear() + 1;
  const last = new Date(span.end).getUTCFullYear();
  for (let y = first; y <= last; y++) ticks.push(Date.UTC(y, 0, 1));
  return ticks;
};

/** Keep a marker label inside the track: centred, or pinned to the edge it is near. */
export const labelTransform = (pct: number): string =>
  pct < 7 ? 'translateX(-12%)' : pct > 93 ? 'translateX(-88%)' : 'translateX(-50%)';
