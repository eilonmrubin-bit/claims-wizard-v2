/**
 * Switching the pattern type keeps what was entered: the new type starts from the entered hours,
 * not from the default week. Only fills in the form; the calculation reads the result as if typed.
 */
import type { DayTypeInput, PatternLevelB, PatternLevelC, RestDay, ShiftEntry, WeekPattern, WorkPattern } from '../types';
import { deepClone, isOvernightShift, shiftLengthMinutes } from '../components/weekPanel/weekUtils';
import { materializeWeek } from './helpers';

const DAYS_IN_WEEK = 7;
const REST_DAY_INDEX: Record<RestDay, number> = { saturday: 6, friday: 5, sunday: 0 };

/** The weekly pattern's week, every work day with its own hours */
export const enteredWeek = (pattern: WorkPattern): WeekPattern => {
  const { workDays, perDay } = materializeWeek(
    pattern.work_days ?? [], pattern.per_day ?? {}, pattern.default_shifts ?? [], pattern.default_breaks ?? [],
  );
  const days = perDay;
  return deepClone({
    work_days: workDays,
    per_day: Object.fromEntries(workDays.filter((d) => days[d]).map((d) => [d, days[d]])),
  });
};

/** A cyclic pattern of two weeks, both as the entered week */
export const cycleFromWeek = (pattern: WorkPattern): PatternLevelB => ({
  cycle_length: 2,
  cycle: [enteredWeek(pattern), enteredWeek(pattern)],
});

const round = (value: number, digits: number) => Math.round(value * 10 ** digits) / 10 ** digits;

/** The shifts of a week by the day they start on (a night shift that "ends here" starts the day before) */
const shiftsByDay = (week: WeekPattern): Map<number, ShiftEntry[]> => {
  const days = new Map<number, ShiftEntry[]>();
  for (const day of week.work_days ?? []) {
    for (const shift of week.per_day?.[day]?.shifts ?? []) {
      if (!shift.start_time || !shift.end_time) continue;
      const start = shift.anchor === 'ends_here' && isOvernightShift(shift) ? (day + DAYS_IN_WEEK - 1) % DAYS_IN_WEEK : day;
      days.set(start, [...(days.get(start) ?? []), shift]);
    }
  }
  return days;
};

/**
 * The statistical form of the entered weeks: how many days a week of each kind, and their average
 * hours and break. `base` keeps its values for kinds of day that do not appear in the weeks.
 */
export const statisticsFromWeeks = (weeks: WeekPattern[], restDay: RestDay, base: PatternLevelC): PatternLevelC => {
  const rest = REST_DAY_INDEX[restDay];
  const eve = (rest + DAYS_IN_WEEK - 1) % DAYS_IN_WEEK;
  const totals: Record<string, { days: number; minutes: number; breaks: number }> = {};
  let weekCount = 0;
  for (const week of weeks) {
    const repeats = week.repeats || 1;
    weekCount += repeats;
    for (const [day, shifts] of shiftsByDay(week)) {
      const kind = shifts.some(isOvernightShift) ? 'night' : day === rest ? 'rest_day' : day === eve ? 'eve_of_rest' : 'regular';
      const t = totals[kind] ??= { days: 0, minutes: 0, breaks: 0 };
      t.days += repeats;
      t.minutes += repeats * shifts.reduce((sum, s) => sum + shiftLengthMinutes(s), 0);
      t.breaks += repeats * shifts.reduce((sum, s) => sum + (s.break_minutes ?? 0), 0);
    }
  }
  if (weekCount === 0 || Object.keys(totals).length === 0) return base;
  return {
    ...base,
    input_mode: 'duration',
    day_types: base.day_types.map((dt): DayTypeInput => {
      const t = totals[dt.type_id];
      if (!t) return { ...dt, count: 0 };
      return {
        ...dt,
        count: round(t.days / weekCount, 1),
        count_period: 'weekly',
        hours: round(t.minutes / t.days / 60, 2),
        break_minutes: Math.round(t.breaks / t.days),
      };
    }),
  };
};
