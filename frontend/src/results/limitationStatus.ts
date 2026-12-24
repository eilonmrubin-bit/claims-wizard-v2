import type { CSSProperties } from 'react';
import type { PartialMonth } from './types';
import { formatCurrency, formatDate, formatNumber, isoDayNumber } from './format';

/**
 * Where a date range sits relative to the limitation window start.
 * Display only: amounts always come from the SSOT, this only picks the icon/style.
 */
export type ClaimStatus = 'claimable' | 'partial' | 'excluded';

const dayNumber = (year: number, month: number, day: number): number =>
  Date.UTC(year, month - 1, day) / 86400000;

/** Status of [startIso, endIso] relative to the window start (inclusive dates, timezone free). */
export const rangeClaimStatus = (startIso: string, endIso: string, windowStart?: string): ClaimStatus => {
  if (!windowStart) return 'claimable';
  const ws = isoDayNumber(windowStart);
  if (Number.isNaN(ws)) return 'claimable';
  if (isoDayNumber(endIso) < ws) return 'excluded';
  if (isoDayNumber(startIso) >= ws) return 'claimable';
  return 'partial';
};

/** Status of a calendar month [year, month] relative to the window start. */
export const monthClaimStatus = (month: [number, number], windowStart?: string): ClaimStatus => {
  if (!windowStart) return 'claimable';
  const ws = isoDayNumber(windowStart);
  if (Number.isNaN(ws)) return 'claimable';
  const first = dayNumber(month[0], month[1], 1);
  const last = dayNumber(month[0], month[1] + 1, 0);
  if (last < ws) return 'excluded';
  if (first >= ws) return 'claimable';
  return 'partial';
};

/** Combine several statuses (e.g. the months of a year). */
export const combineClaimStatus = (statuses: ClaimStatus[]): ClaimStatus => {
  if (statuses.length === 0) return 'claimable';
  if (statuses.every(s => s === 'excluded')) return 'excluded';
  if (statuses.every(s => s === 'claimable')) return 'claimable';
  return 'partial';
};

/** SSOT partial-month entry for a month, if the backend provided one. */
export const findPartialMonth = (
  partialMonths: PartialMonth[] | null | undefined,
  month: [number, number],
): PartialMonth | undefined =>
  partialMonths?.find(pm => pm.month[0] === month[0] && pm.month[1] === month[1]);

export const claimRowClass = (status: ClaimStatus): string =>
  status === 'excluded' ? 'row-excluded' : '';

export const claimValueStyle = (status: ClaimStatus): CSSProperties => ({
  color: status === 'excluded' ? 'var(--c-text-2)' : 'var(--c-accent)',
  textDecoration: status === 'excluded' ? 'line-through' : 'none',
});
/** A row of a breakdown table that the limitation window cuts in the middle */
export interface PartialRow {
  /** e.g. "שנת 2019", "שנת העבודה ה-4 (01.02.2019 – 31.01.2020)" */
  label: string;
  claimed: number;
  full: number;
  /** Share of the employed days inside the window, when the claim is divided by days */
  fraction?: number | null;
  /** What was claimed, when it is not "the part from the window start on" (e.g. dated holidays) */
  claimedWhat?: string;
}

/** One plain sentence per partly time-barred row, under the table. */
export const partialSentence = (row: PartialRow, windowStart: string | undefined, unit: 'year' | 'month' = 'year'): string => {
  const part = unit === 'year' ? 'השנה' : 'החודש';
  const inPart = unit === 'year' ? 'בשנה זו' : 'בחודש זה';
  const from = windowStart ? `תקופת התביעה מתחילה ב-${formatDate(windowStart)}, ולכן` : 'לכן';
  const pct = row.fraction != null && row.fraction > 0 && row.fraction < 1
    ? ` (${formatNumber(row.fraction * 100, 1)}% מימי ההעסקה ${inPart})`
    : '';
  const what = row.claimedWhat ?? `נתבע רק החלק שמתאריך זה ואילך${pct}`;
  return `${row.label}: חלק מ${part} התיישן. ${from} ${what}: ${formatCurrency(row.claimed)} מתוך ${formatCurrency(row.full)}.`;
};

