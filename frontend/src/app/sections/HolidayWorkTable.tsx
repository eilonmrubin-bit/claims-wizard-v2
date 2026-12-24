import { useEffect, useState } from 'react';
import { Checkbox, Tooltip } from 'antd';
import dayjs from 'dayjs';
import type { HolidayId, SSOTInput } from '../../types';
import { HOLIDAYS, employmentYears, isWorkedInYear, setAllYears, setOneYear } from '../holidayWork';
import type { HolidayWork } from '../holidayWork';

const DAYS = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];

interface Props {
  work: HolidayWork;
  periods: SSOTInput['employment_periods'];
  onChange: (w: HolidayWork) => void;
}

/** The holidays the worker worked on: a mark for all years, and beside it each year of the employment */
export default function HolidayWorkTable({ work, periods, onChange }: Props) {
  const years = employmentYears(periods);
  const [first, last] = [years[0], years[years.length - 1]];
  const [dates, setDates] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!first) return;
    let current = true;
    fetch(`/reference/holidays?from_year=${first}&to_year=${last}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((rows: { holiday_id: HolidayId; date: string }[]) => {
        if (current) setDates(Object.fromEntries(rows.map((h) => [`${h.holiday_id}|${h.date.slice(0, 4)}`, h.date])));
      })
      .catch(() => { /* without the dates every year can still be marked */ });
    return () => { current = false; };
  }, [first, last]);

  const employedOn = (date: string) => periods.some((p) => p.start <= date && date <= p.end);

  return (
    <div className="holiday-work">
      <table>
        <thead>
          <tr>
            <th scope="col">חג</th>
            <th scope="col">כל השנים</th>
            {years.map((y) => <th scope="col" key={y}>{y}</th>)}
          </tr>
        </thead>
        <tbody>
          {HOLIDAYS.map(({ id, name }) => {
            const general = !!work.worked_holidays?.includes(id);
            const mixed = (work.worked_holiday_exceptions ?? []).some((x) => x.holiday_id === id && years.includes(x.year));
            return (
              <tr key={id}>
                <th scope="row">{name}</th>
                <td>
                  <Checkbox
                    aria-label={`${name}, כל השנים`}
                    checked={general && !mixed}
                    indeterminate={mixed}
                    onChange={(e) => onChange(setAllYears(work, id, e.target.checked))}
                  />
                </td>
                {years.map((y) => {
                  const date = dates[`${id}|${y}`];
                  if (date && !employedOn(date)) {
                    return (
                      <td key={y}>
                        <Tooltip title="לא הועסק בתאריך החג"><span className="holiday-work-out">–</span></Tooltip>
                      </td>
                    );
                  }
                  const when = date ? `יום ${DAYS[dayjs(date).day()]}, ${dayjs(date).format('DD.MM.YYYY')}` : undefined;
                  return (
                    <td key={y}>
                      <Tooltip title={when}>
                        <Checkbox
                          aria-label={`${name} ${y}`}
                          checked={isWorkedInYear(work, id, y)}
                          onChange={(e) => onChange(setOneYear(work, id, y, e.target.checked))}
                        />
                      </Tooltip>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
