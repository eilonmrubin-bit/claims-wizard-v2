import { describe, expect, it } from 'vitest';
import {
  HOLIDAYS, employmentYears, holidayWorkFromList, holidayWorkMode, isWorkedInYear, setAllYears, setHolidayWorkMode, setOneYear,
} from './holidayWork';

describe('which holidays were worked', () => {
  it('keeps none and all as the plain yes / no, and a part as a list', () => {
    expect(holidayWorkMode(holidayWorkFromList([]))).toBe('none');
    expect(holidayWorkMode(holidayWorkFromList(HOLIDAYS.map((h) => h.id)))).toBe('all');
    expect(holidayWorkMode(holidayWorkFromList(['pesach']))).toBe('some');
  });

  it('an old client has a mode without the new fields', () => {
    expect(holidayWorkMode({ worked_on_holidays: true })).toBe('all');
    expect(holidayWorkMode({})).toBe('none');
  });

  it('opens the table with what was marked until now', () => {
    expect(setHolidayWorkMode({ worked_on_holidays: true }, 'some').worked_holidays).toHaveLength(9);
    expect(setHolidayWorkMode({ worked_on_holidays: false }, 'some').worked_holidays).toEqual([]);
  });

  it('one year differs, and is dropped when it no longer differs', () => {
    let w = setOneYear(holidayWorkFromList(['pesach']), 'pesach', 2023, false);
    expect(isWorkedInYear(w, 'pesach', 2023)).toBe(false);
    expect(isWorkedInYear(w, 'pesach', 2024)).toBe(true);
    w = setOneYear(w, 'pesach', 2023, true);
    expect(w.worked_holiday_exceptions).toEqual([]);
  });

  it('a mark for all years replaces the exceptions of that holiday only', () => {
    let w = setOneYear(holidayWorkFromList(['pesach']), 'pesach', 2023, false);
    w = setOneYear(w, 'shavuot', 2022, true);
    w = setAllYears(w, 'pesach', true);
    expect(isWorkedInYear(w, 'pesach', 2023)).toBe(true);
    expect(isWorkedInYear(w, 'shavuot', 2022)).toBe(true);
  });

  it('lists the years of the employment, breaks included', () => {
    expect(employmentYears([
      { id: 'b', start: '2024-01-01', end: '2024-05-01' }, { id: 'a', start: '2021-06-01', end: '2022-02-01' },
    ])).toEqual([2021, 2022, 2023, 2024]);
    expect(employmentYears([{ id: 'a', start: '', end: '' }])).toEqual([]);
  });
});
