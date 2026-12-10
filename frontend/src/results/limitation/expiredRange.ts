import { formatMonth } from '../format';

/** "2015" or "2015–2017" for a sorted list of years */
export function yearsRange(years: number[]): string {
  if (years.length === 0) return '';
  const first = Math.min(...years);
  const last = Math.max(...years);
  return first === last ? `${first}` : `${first}–${last}`;
}

/** "ינואר 2015 – יוני 2017" for a sorted list of [year, month] */
export function monthsRange(months: [number, number][]): string {
  if (months.length === 0) return '';
  const first = formatMonth(months[0]);
  const last = formatMonth(months[months.length - 1]);
  return first === last ? first : `${first} – ${last}`;
}
