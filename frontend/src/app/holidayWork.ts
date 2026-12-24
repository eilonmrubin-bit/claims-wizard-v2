/**
 * Which holidays the worker worked on (holidays/SKILL.md §Which Holidays): none, all, or a list of
 * holidays with exceptions for single years. Pure functions over the form's four fields.
 */
import type { HolidayId, HolidayWorkException, SSOTInput } from '../types';

export const HOLIDAYS: { id: HolidayId; name: string }[] = [
  { id: 'rosh_hashana_1', name: "ראש השנה א'" },
  { id: 'rosh_hashana_2', name: "ראש השנה ב'" },
  { id: 'yom_kippur', name: 'יום כיפור' },
  { id: 'sukkot', name: 'סוכות' },
  { id: 'shmini_atzeret', name: 'שמיני עצרת' },
  { id: 'pesach', name: 'פסח' },
  { id: 'pesach_7', name: 'שביעי של פסח' },
  { id: 'yom_haatzmaut', name: 'יום העצמאות' },
  { id: 'shavuot', name: 'שבועות' },
];

export type HolidayWorkMode = 'none' | 'all' | 'some';
export type HolidayWork = Pick<SSOTInput, 'worked_on_holidays' | 'worked_holidays' | 'worked_holiday_exceptions'>;

/** The list in calendar order, with one holiday added or removed */
export const toggleHoliday = (list: HolidayId[], id: HolidayId, worked: boolean): HolidayId[] =>
  HOLIDAYS.map((h) => h.id).filter((h) => (h === id ? worked : list.includes(h)));

/** The fields for a list of holidays: none and all are kept as the plain yes / no */
export const holidayWorkFromList = (list: HolidayId[]): HolidayWork => {
  const all = list.length === HOLIDAYS.length;
  return {
    worked_on_holidays: all,
    worked_holidays: all || list.length === 0 ? null : [...list],
    worked_holiday_exceptions: [],
  };
};

export const holidayWorkMode = (w: HolidayWork): HolidayWorkMode =>
  Array.isArray(w.worked_holidays) ? 'some' : w.worked_on_holidays ? 'all' : 'none';

/** Changing the mode: "some" starts from what was marked until now */
export const setHolidayWorkMode = (w: HolidayWork, mode: HolidayWorkMode): HolidayWork => {
  if (mode !== 'some') return { worked_on_holidays: mode === 'all', worked_holidays: null, worked_holiday_exceptions: [] };
  if (holidayWorkMode(w) === 'some') return w;
  return {
    worked_on_holidays: false,
    worked_holidays: w.worked_on_holidays ? HOLIDAYS.map((h) => h.id) : [],
    worked_holiday_exceptions: [],
  };
};

const exceptionOf = (w: HolidayWork, id: HolidayId, year: number): HolidayWorkException | undefined =>
  w.worked_holiday_exceptions?.find((x) => x.holiday_id === id && x.year === year);

export const isWorkedInYear = (w: HolidayWork, id: HolidayId, year: number): boolean =>
  exceptionOf(w, id, year)?.worked ?? !!w.worked_holidays?.includes(id);

/** All years: the holiday's own exceptions are cleared, so what is marked is what applies */
export const setAllYears = (w: HolidayWork, id: HolidayId, worked: boolean): HolidayWork => ({
  ...w,
  worked_holidays: toggleHoliday(w.worked_holidays ?? [], id, worked),
  worked_holiday_exceptions: (w.worked_holiday_exceptions ?? []).filter((x) => x.holiday_id !== id),
});

/** One year: kept only when it differs from the holiday's mark for all years */
export const setOneYear = (w: HolidayWork, id: HolidayId, year: number, worked: boolean): HolidayWork => {
  const others = (w.worked_holiday_exceptions ?? []).filter((x) => x.holiday_id !== id || x.year !== year);
  const same = !!w.worked_holidays?.includes(id) === worked;
  return { ...w, worked_holiday_exceptions: same ? others : [...others, { year, holiday_id: id, worked }] };
};

/** The calendar years of the employment, first to last (empty until the dates are entered) */
export const employmentYears = (periods: SSOTInput['employment_periods']): number[] => {
  const dated = periods.filter((p) => p.start && p.end && p.start <= p.end);
  if (dated.length === 0) return [];
  const first = Math.min(...dated.map((p) => Number(p.start.slice(0, 4))));
  const last = Math.max(...dated.map((p) => Number(p.end.slice(0, 4))));
  if (!(first >= 1948) || last > 2100) return [];
  return Array.from({ length: last - first + 1 }, (_, i) => first + i);
};
