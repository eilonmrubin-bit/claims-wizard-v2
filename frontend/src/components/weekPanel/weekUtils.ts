/**
 * Week editor helpers: day names, default shift, time arithmetic and day warnings.
 */

import type { ShiftEntry, ShiftType, RestDay, TimeRange } from '../../types';

export const deepClone = <T,>(obj: T): T => JSON.parse(JSON.stringify(obj));

export const DAY_NAMES: Record<number, string> = {
  0: 'ראשון',
  1: 'שני',
  2: 'שלישי',
  3: 'רביעי',
  4: 'חמישי',
  5: 'שישי',
  6: 'שבת',
};

export const NO_RANGES: TimeRange[] = [];

export const DEFAULT_SHIFT: ShiftEntry = {
  start_time: '07:00:00',
  end_time: '16:00:00',
  break_minutes: 0,
  shift_type: 'day',
  duration_hours: 9,
};

export const timeToMinutes = (t: string): number => {
  if (!t) return 0;
  const parts = t.split(':');
  return parseInt(parts[0], 10) * 60 + parseInt(parts[1] || '0', 10);
};

/** Ends on the next calendar day. Equal start and end = a 24-hour shift, also overnight. */
export const isOvernightShift = (shift: ShiftEntry): boolean => {
  if (!shift.start_time || !shift.end_time) return false;
  return timeToMinutes(shift.end_time) <= timeToMinutes(shift.start_time);
};

/** Length in minutes as the calculation reads it (end <= start runs into the next day) */
export const shiftLengthMinutes = (shift: ShiftEntry): number => {
  const d = timeToMinutes(shift.end_time) - timeToMinutes(shift.start_time);
  return d > 0 ? d : d + 24 * 60;
};

export const minutesToTime = (mins: number): string => {
  const m = ((Math.round(mins) % 1440) + 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}:00`;
};

/** Duration-mode view of a shift, read from its real times */
export const durationView = (shift: ShiftEntry): { type: ShiftType; hours: number } => ({
  type: isOvernightShift(shift) ? 'night' : 'day',
  hours: shiftLengthMinutes(shift) / 60,
});

export interface DayWarnings {
  fullDay: number[];             // shift indexes with start == end
  overlaps: [number, number][];  // pairs of shift indexes that overlap in time
}

export const dayWarnings = (shifts: ShiftEntry[]): DayWarnings => {
  const fullDay: number[] = [];
  const spans = shifts.map((s, i) => {
    if (s.start_time && s.end_time && timeToMinutes(s.start_time) === timeToMinutes(s.end_time)) fullDay.push(i);
    const start = timeToMinutes(s.start_time) - (isOvernightShift(s) && s.anchor === 'ends_here' ? 24 * 60 : 0);
    return [start, start + shiftLengthMinutes(s)];
  });
  const overlaps: [number, number][] = [];
  for (let a = 0; a < spans.length; a++) {
    for (let b = a + 1; b < spans.length; b++) {
      if (spans[a][0] < spans[b][1] && spans[b][0] < spans[a][1]) overlaps.push([a, b]);
    }
  }
  return { fullDay, overlaps };
};

export const isTyping = (el: EventTarget | null): boolean =>
  el instanceof HTMLElement &&
  (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));

export const getStatusTag = (day: number, restDay: RestDay): string | null => {
  if (restDay === 'saturday') {
    if (day === 6) return 'יום מנוחה';
    if (day === 5) return 'ערב מנוחה';
  } else if (restDay === 'friday') {
    if (day === 5) return 'יום מנוחה';
    if (day === 4) return 'ערב מנוחה';
  } else if (restDay === 'sunday') {
    if (day === 0) return 'יום מנוחה';
    if (day === 6) return 'ערב מנוחה';
  }
  return null;
};
