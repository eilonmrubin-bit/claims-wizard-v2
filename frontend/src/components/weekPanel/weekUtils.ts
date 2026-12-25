/**
 * Week editor helpers: day names, default shift, time arithmetic and day warnings.
 */

import type { PatternLevelC, ShiftEntry, ShiftType, RestDay, TimeRange } from '../../types';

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

/**
 * The days (of the previous and the next one) whose shifts overlap this day's: a night shift that ends
 * after the next day's shift started. The overlapping hours are counted twice (user, 25.12.2026).
 * wraps: a week that repeats itself, so its Saturday night meets its own Sunday.
 */
export const overlappingDays = (day: number, shiftsOf: (d: number) => ShiftEntry[], wraps: boolean): number[] => {
  const spans = (d: number, offset: number) => shiftsOf(d)
    .filter((s) => s.start_time && s.end_time)
    .map((s) => {
      const start = offset * 24 * 60 + timeToMinutes(s.start_time)
        - (isOvernightShift(s) && s.anchor === 'ends_here' ? 24 * 60 : 0);
      return [start, start + shiftLengthMinutes(s)];
    });
  const own = spans(day, 0);
  return [-1, 1]
    .filter((side) => wraps || (day + side >= 0 && day + side <= 6))
    .filter((side) => spans((day + side + 7) % 7, side).some((a) => own.some((b) => a[0] < b[1] && b[0] < a[1])))
    .map((side) => (day + side + 7) % 7);
};

/**
 * A statistical pattern whose night shift lasts into the next day's shift. Only hours entered: the
 * calculation starts a night at 22:00 and any other shift at 07:00.
 */
export const nightMeetsDay = (level: PatternLevelC): boolean => {
  const span = (id: string) => {
    const t = level.day_types.find((x) => x.type_id === id && x.count > 0);
    if (!t) return null;
    const start = timeToMinutes(t.shift_start || (id === 'night' ? '22:00' : '07:00'));
    if (!t.shift_start || !t.shift_end) return [start, start + t.hours * 60];
    const end = timeToMinutes(t.shift_end);
    return [start, end > start ? end : end + 24 * 60];
  };
  const night = span('night');
  return !!night && ['regular', 'eve_of_rest', 'rest_day'].some((id) => {
    const other = span(id);
    return !!other && night[1] > other[0] + 24 * 60;
  });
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
