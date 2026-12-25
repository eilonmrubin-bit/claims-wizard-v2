import { useMemo } from 'react';
import {
  Collapse,
  Tag,
  Row,
  Col,
  Typography,
  Space,
  Alert,
} from 'antd';
import {
  CalendarOutlined,
} from '@ant-design/icons';
import type { ShiftData, WeekData } from '../types';
import { countText, formatCurrency, formatDate, formatHours, formatMonth, formatNumber } from '../format';
import { formatTime, formatDateTime, getClaimLabel, getTierColor, dayOfWeekFromDate, thresholdReasonText, isYouthShift, restText, restRegularPct, shiftDay, shiftMonthKey } from './helpers';
import { usePresentation } from '../presentationContext';
import type { OtHoursData } from '../presentationTypes';

import { monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';

const { Text } = Typography;

/** Display Tags for hours summary */
const EMPTY_HOURS: OtHoursData = { shifts: 0, regular: 0, rest_regular: 0, ot1: 0, rest_ot1: 0, ot2: 0, rest_ot2: 0, claim: 0 };

/** Display Tags for the hours of a year, month, week or day: SSOT layer 8 (presentation.overtime_screen.hours) */
const HoursSummaryTags: React.FC<{ hoursKey: string; compact?: boolean }> = ({ hoursKey, compact }) => {
  const h = usePresentation().overtime_screen?.hours?.[hoursKey] ?? EMPTY_HOURS;
  return (
    <Space size={6} wrap>
      {h.regular > 0.005 && <Tag>{formatHours(h.regular)} שעות רגילות</Tag>}
      {(h.order_friday ?? 0) > 0.005 && <Tag color="gold">{formatHours(h.order_friday ?? 0)} שעות ביום שישי (150%)</Tag>}
      {h.rest_regular > 0.005 && <Tag color="gold">{formatHours(h.rest_regular)} שעות מנוחה רגילות ({Math.round(h.rest_regular_pct ?? 150)}%)</Tag>}
      {h.ot1 > 0.005 && <Tag color="gold">{formatHours(h.ot1)} ב-125%</Tag>}
      {h.rest_ot1 > 0.005 && <Tag color="gold">{formatHours(h.rest_ot1)} שעות מנוחה נוספות (175%)</Tag>}
      {h.ot2 > 0.005 && <Tag color="gold">{formatHours(h.ot2)} ב-150%</Tag>}
      {h.rest_ot2 > 0.005 && <Tag color="gold">{formatHours(h.rest_ot2)} שעות מנוחה נוספות (200%)</Tag>}
      {!compact && <Tag color="gold">{formatCurrency(h.claim)}</Tag>}
    </Space>
  );
};

// Single shift detail component
const ShiftDetail: React.FC<{ shift: ShiftData }> = ({ shift }) => {
  return (
    <div style={{ padding: '8px 0' }}>
      <Row gutter={16}>
        <Col span={6}>
          <Text type="secondary">שעות המשמרת: </Text>
          <div className="ltr-number">{formatTime(shift.start)} - {formatTime(shift.end)}</div>
        </Col>
        <Col span={4}>
          <Text type="secondary">שעות נטו: </Text>
          <div>{formatNumber(shift.net_hours, 2)} שעות</div>
        </Col>
        <Col span={4}>
          <Text type="secondary">סף שעות רגילות: </Text>
          <div>{shift.threshold} ({thresholdReasonText(shift)})</div>
        </Col>
        <Col span={5}>
          <Text type="secondary">פירוט שעות: </Text>
          <div>
            {/* Regular hours - split if rest window */}
            {(shift.non_rest_regular_hours || 0) > 0 && (
              <span style={{ color: shift.order_friday ? 'var(--c-accent)' : 'var(--c-text-2)' }}>{formatHours(shift.non_rest_regular_hours)} {shift.order_friday ? '(150%, יום שישי)' : 'רגיל'}</span>
            )}
            {(shift.rest_window_regular_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-accent)' }}>{(shift.non_rest_regular_hours || 0) > 0 ? ' + ' : ''}{formatHours(shift.rest_window_regular_hours)} {restText(shift)}</span>
            )}
            {/* Fallback if no split data */}
            {!(shift.non_rest_regular_hours || 0) && !(shift.rest_window_regular_hours || 0) && shift.regular_hours > 0 && (
              <span style={{ color: 'var(--c-text-2)' }}>{formatHours(shift.regular_hours)} רגיל</span>
            )}
            {/* OT tier 1 - split rest/non-rest */}
            {(shift.non_rest_ot_tier1_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-accent)' }}> + {formatHours(shift.non_rest_ot_tier1_hours)} (125%)</span>
            )}
            {(shift.rest_window_ot_tier1_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-accent)' }}> + {formatHours(shift.rest_window_ot_tier1_hours)} (175%, {restText(shift)})</span>
            )}
            {/* Fallback tier1 - if no split data */}
            {!(shift.non_rest_ot_tier1_hours || 0) && !(shift.rest_window_ot_tier1_hours || 0) && shift.ot_tier1_hours > 0 && (
              <span style={{ color: 'var(--c-accent)' }}> + {formatHours(shift.ot_tier1_hours)} (125%)</span>
            )}
            {/* OT tier 2 - split rest/non-rest */}
            {(shift.non_rest_ot_tier2_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-accent)' }}> + {formatHours(shift.non_rest_ot_tier2_hours)} (150%)</span>
            )}
            {(shift.rest_window_ot_tier2_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-accent)', fontWeight: 600 }}> + {formatHours(shift.rest_window_ot_tier2_hours)} (200%, {restText(shift)})</span>
            )}
            {/* Fallback tier2 - if no split data */}
            {!(shift.non_rest_ot_tier2_hours || 0) && !(shift.rest_window_ot_tier2_hours || 0) && shift.ot_tier2_hours > 0 && (
              <span style={{ color: 'var(--c-accent)' }}> + {formatHours(shift.ot_tier2_hours)} (150%)</span>
            )}
          </div>
        </Col>
        <Col span={5}>
          <Text type="secondary">לתביעה: </Text>
          <div className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
            {formatCurrency(shift.claim_amount || 0)}
          </div>
        </Col>
      </Row>

      {/* Why: a named eve of rest lowers the threshold; a holiday is priced as the rest day */}
      {(shift.eve_name || shift.rest_name || shift.order_friday || isYouthShift(shift)) && (
        <div style={{ marginTop: 6, color: 'var(--c-text-2)' }}>
          {isYouthShift(shift) && !shift.eve_name && (
            <div>טרם מלאו לעובד 18 שנה, ולכן הסף הוא {shift.threshold} שעות ביום ו-40 שעות בשבוע, לפי חוק עבודת הנוער.</div>
          )}
          {shift.eve_name && <div>{shift.eve_name}: ערב מנוחה, ולכן הסף הוא {shift.threshold} שעות.</div>}
          {shift.order_friday && <div>יום שישי במקום עבודה של חמישה ימים בשבוע: לפי צו ההרחבה בחקלאות, כל שעה שלפני זמן המנוחה מתומחרת ב-150%.</div>}
          {shift.rest_name && (
            <div>
              {shift.rest_name}: השעות בתוך זמן המנוחה מתומחרות כעבודה במנוחה ({restRegularPct(shift)}% ומעלה)
              {shift.rest_name !== 'שבת' && shift.rest_name !== 'יום שישי' && shift.rest_name !== 'יום ראשון' ? ', כי עבודה בחג משולמת כעבודה ביום המנוחה.' : '.'}
            </div>
          )}
        </div>
      )}

      {/* Pricing breakdown (only rows with an amount) */}
      {shift.pricing_breakdown && shift.pricing_breakdown.some((item) => item.claim_amount !== 0) && (
        <div style={{ marginTop: 8, padding: '8px 12px', background: 'var(--c-surface-2)', borderRadius: 4 }}>
          <Text type="secondary" style={{ fontSize: '0.85em' }}>פירוט תמחור:</Text>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 4 }}>
            {shift.pricing_breakdown
              .filter((item) => item.claim_amount !== 0)
              .map((item, idx) => (
                <Tag key={idx} color={getTierColor(item.tier, item.in_rest)} style={{ marginBottom: 4 }}>
                  {formatNumber(item.hours, 2)}ש׳ × {formatCurrency(item.hourly_wage)} × {getClaimLabel(item.claim_multiplier)}
                  {item.in_rest && ` (${restText(shift)})`}
                  {item.unpaid_base && ' (כולל השעה עצמה, שלא שולמה בשכר)'}
                  {' = '}
                  {formatCurrency(item.claim_amount)}
                </Tag>
              ))}
          </div>
        </div>
      )}
    </div>
  );
};

// Day collapse item
const DayCollapseItem: React.FC<{ date: string; shifts: ShiftData[] }> = ({ shifts }) => {
  return (
    <div>
      {shifts.map((shift, idx) => (
        <div key={shift.id} style={{ borderBottom: idx < shifts.length - 1 ? '1px solid rgba(154, 123, 47, 0.1)' : 'none' }}>
          <Text strong style={{ color: 'var(--c-text-2)' }}>משמרת {idx + 1}</Text>
          <ShiftDetail shift={shift} />
        </div>
      ))}
    </div>
  );
};

// Week collapse item with rest window info
const WeekCollapseContent: React.FC<{
  week: WeekData;
  shifts: ShiftData[];
  allWeekShifts?: ShiftData[];
  currentMonth?: string;
}> = ({ week, shifts, allWeekShifts, currentMonth }) => {
  // Group shifts by the day they are listed on (current month shifts)
  const shiftsByDate: Record<string, ShiftData[]> = {};
  shifts.forEach((shift) => {
    if (!shiftsByDate[shiftDay(shift)]) shiftsByDate[shiftDay(shift)] = [];
    shiftsByDate[shiftDay(shift)].push(shift);
  });

  // Find ghost days (shifts from other months in the same week)
  const ghostDays: Record<string, { shifts: ShiftData[]; monthName: string }> = {};
  if (allWeekShifts && currentMonth) {
    allWeekShifts.forEach((shift) => {
      const shiftMonth = shiftMonthKey(shift);
      if (shiftMonth !== currentMonth) {
        if (!ghostDays[shiftDay(shift)]) {
          ghostDays[shiftDay(shift)] = {
            shifts: [],
            monthName: formatMonth([Number(shiftMonth.slice(0, 4)), Number(shiftMonth.slice(5, 7))]),
          };
        }
        ghostDays[shiftDay(shift)].shifts.push(shift);
      }
    });
  }

  // Days of this week that belong to another month: one plain line per month instead of empty rows
  const otherMonths: { monthName: string; first: string; last: string; count: number }[] = [];
  Object.keys(ghostDays).sort().forEach((date) => {
    const g = ghostDays[date];
    const cur = otherMonths.find(m => m.monthName === g.monthName);
    if (cur) { cur.last = date; cur.count += g.shifts.length; }
    else otherMonths.push({ monthName: g.monthName, first: date, last: date, count: g.shifts.length });
  });
  const crossesMonths = otherMonths.length > 0;
  const thisMonthName = currentMonth ? formatMonth([Number(currentMonth.slice(0, 4)), Number(currentMonth.slice(5, 7))]) : '';

  const allDates = Object.keys(shiftsByDate).sort();

  const dayItems = allDates.map((date) => {
    const dayShifts = shiftsByDate[date] || [];
    const dayOfWeek = dayOfWeekFromDate(date);

    return {
      key: date,
      label: (
        <Space>
          <CalendarOutlined />
          <span style={{ fontWeight: 500 }}>{dayOfWeek}</span>
          <span className="ltr-number">{formatDate(date)}</span>
          {dayShifts.some(isYouthShift) && <Tag color="gold">מתחת לגיל 18</Tag>}
          {[...new Set(dayShifts.flatMap((sh) => [sh.rest_name, sh.eve_name]).filter(Boolean))].map((name) => (
            <Tag key={name} color="gold">{name}</Tag>
          ))}
          <Tag>{countText(dayShifts.length, 'משמרת אחת', 'משמרות')}</Tag>
          <HoursSummaryTags hoursKey={`day:${date}`} />
        </Space>
      ),
      children: <DayCollapseItem date={date} shifts={dayShifts} />,
    };
  });

  return (
    <div>
      {/* Week info */}
      <div style={{ marginBottom: 16, padding: '12px 16px', background: 'rgba(154, 123, 47, 0.05)', borderRadius: 8 }}>
        {crossesMonths && (
          <div style={{ lineHeight: 1.7 }}>
            <div>
              השבוע <span className="ltr-number">{formatDate(week.start_date)}</span> עד <span className="ltr-number">{formatDate(week.end_date)}</span> מתחלק בין שני חודשים.
              כאן מוצגים רק הימים של {thisMonthName}.
              {otherMonths.map((m) => (
                <span key={m.monthName}>
                  {' '}{m.count === 1 ? 'המשמרת של' : 'המשמרות של'}{' '}
                  {m.first === m.last
                    ? <span className="ltr-number">{formatDate(m.first)}</span>
                    : <><span className="ltr-number">{formatDate(m.first)}</span> עד <span className="ltr-number">{formatDate(m.last)}</span></>}
                  {m.count === 1 ? ' מוצגת' : ' מוצגות'} ב{m.monthName}.
                </span>
              ))}
            </div>
            <div>
              השעות הנוספות השבועיות נספרות על השבוע כולו: {week.distinct_work_days} ימי עבודה (שבוע של {week.week_type} ימים),
              {' '}{formatHours(week.total_regular_hours)} שעות רגילות ו-{formatHours(week.weekly_ot_hours)} שעות נוספות שבועיות (מעל {week.weekly_threshold} שעות).
            </div>
          </div>
        )}
        {!crossesMonths && (
        <Row gutter={16}>
          <Col span={6}>
            <Text type="secondary">סוג שבוע:</Text>
            <div>
              <Tag color={week.week_type === 5 ? 'green' : 'blue'}>שבוע של {week.week_type} ימי עבודה</Tag>
              {week.is_partial && <Tag color="purple">שבוע חלקי</Tag>}
            </div>
          </Col>
          <Col span={6}>
            <Text type="secondary">ימי עבודה:</Text>
            <div>{week.distinct_work_days}</div>
          </Col>
          <Col span={6}>
            <Text type="secondary">שעות רגילות:</Text>
            <div>{formatHours(week.total_regular_hours)}</div>
          </Col>
          <Col span={6}>
            <Text type="secondary">שעות נוספות שבועיות (מעל {week.weekly_threshold}): </Text>
            <div style={{ color: week.weekly_ot_hours > 0 ? 'var(--c-accent)' : undefined }}>
              {formatHours(week.weekly_ot_hours)}
            </div>
          </Col>
        </Row>
        )}

        {/* Rest window info - only show if there's work in rest window */}
        {week.rest_window_work_hours > 0 && (
          <Row gutter={16} style={{ marginTop: 12, padding: '8px 12px', background: 'var(--c-accent-bg)', borderRadius: 8 }}>
            <Col span={24} style={{ marginBottom: 8 }}>
              <Text strong>
                עבודה בחלון המנוחה השבועי (36 שעות)
              </Text>
            </Col>
            <Col span={8}>
              <Text type="secondary">תחילת חלון:</Text>
              <div className="ltr-number">{formatDateTime(week.rest_window_start)}</div>
            </Col>
            <Col span={8}>
              <Text type="secondary">סוף חלון:</Text>
              <div className="ltr-number">{formatDateTime(week.rest_window_end)}</div>
            </Col>
            <Col span={8}>
              <Text type="secondary">שעות עבודה בחלון:</Text>
              <div style={{ fontWeight: 'bold' }}>
                {formatHours(week.rest_window_work_hours)}
              </div>
            </Col>
          </Row>
        )}

        {/* Partial week info */}
        {week.is_partial && (
          <Alert
            message={`שבוע חלקי — ${week.partial_detail || week.partial_reason}`}
            type="info"
            showIcon
            style={{ marginTop: 8, padding: '6px 12px' }}
          />
        )}
      </div>

      {/* Days collapse */}
      <Collapse items={dayItems} />
    </div>
  );
};

type MonthWeeks = Record<string, ShiftData[]>;           // weekId -> shifts
type YearMonths = Record<string, MonthWeeks>;            // 'YYYY-MM' -> weeks

/** Weeks of one month (rendered only when the month panel is opened) */
const MonthContent: React.FC<{
  month: string;
  monthData: MonthWeeks;
  weekMap: Map<string, WeekData>;
  shiftsByWeek: Map<string, ShiftData[]>;
}> = ({ month, monthData, weekMap, shiftsByWeek }) => {
  const weekItems = Object.keys(monthData)
    .sort((a, b) => {
      const weekA = weekMap.get(a);
      const weekB = weekMap.get(b);
      if (!weekA || !weekB) return 0;
      return weekA.start_date.localeCompare(weekB.start_date);
    })
    .map((weekId) => {
      const weekShifts = monthData[weekId];
      const week = weekMap.get(weekId);
      return {
        key: weekId,
        label: (
          <Space>
            <span>שבוע {week?.week_number || '?'}</span>
            {week && (
              <>
                <span className="ltr-number" style={{ fontSize: '0.85em', color: 'var(--c-text-2)' }}>
                  ({formatDate(week.start_date)} - {formatDate(week.end_date)})
                </span>
                <Tag color={week.week_type === 5 ? 'green' : 'blue'}>שבוע של {week.week_type} ימי עבודה</Tag>
              </>
            )}
            {week?.is_partial && <Tag color="purple">שבוע חלקי</Tag>}
            <Tag>
              {(shiftsByWeek.get(weekId)?.length ?? weekShifts.length) > weekShifts.length ? 'בחודש זה: ' : ''}
              {countText(weekShifts.length, 'משמרת אחת', 'משמרות')}
            </Tag>
            <HoursSummaryTags hoursKey={`week:${month}:${weekId}`} />
          </Space>
        ),
        children: week ? (
          <WeekCollapseContent week={week} shifts={weekShifts} allWeekShifts={shiftsByWeek.get(weekId)} currentMonth={month} />
        ) : (
          <div>{weekShifts.map((s) => <ShiftDetail key={s.id} shift={s} />)}</div>
        ),
      };
    });
  return <Collapse items={weekItems} />;
};

/** Months of one year (rendered only when the year panel is opened) */
const YearContent: React.FC<{
  yearData: YearMonths;
  weekMap: Map<string, WeekData>;
  shiftsByWeek: Map<string, ShiftData[]>;
}> = ({ yearData, weekMap, shiftsByWeek }) => {
  const monthItems = Object.keys(yearData)
    .sort((a, b) => a.localeCompare(b))
    .map((month) => {
      const monthData = yearData[month];
      const monthShifts = Object.values(monthData).flat();
      const monthName = formatMonth([Number(month.slice(0, 4)), Number(month.slice(5, 7))]);
      return {
        key: month,
        label: (
          <Space>
            <span>{monthName}</span>
            <Tag>{countText(monthShifts.length, 'משמרת אחת', 'משמרות')}</Tag>
            <HoursSummaryTags hoursKey={`month:${month}`} />
          </Space>
        ),
        children: <MonthContent month={month} monthData={monthData} weekMap={weekMap} shiftsByWeek={shiftsByWeek} />,
      };
    });
  return <Collapse items={monthItems} />;
};

// OvertimeDetailedTab - פירוט מלא: months wholly outside the limitation window in a closed, greyed drawer
export const OvertimeDetailedTab: React.FC<{ shifts: ShiftData[]; weeks: WeekData[]; windowStart?: string }> = ({
  shifts,
  weeks,
  windowStart,
}) => {
  const { expired, active } = useMemo(() => {
    const ex: ShiftData[] = [];
    const ac: ShiftData[] = [];
    shifts.forEach((sh) => {
      const key = shiftMonthKey(sh);
      const month: [number, number] = [Number(key.slice(0, 4)), Number(key.slice(5, 7))];
      (monthClaimStatus(month, windowStart) === 'excluded' ? ex : ac).push(sh);
    });
    return { expired: ex, active: ac };
  }, [shifts, windowStart]);
  const expiredYears = [...new Set(expired.map((sh) => Number(shiftMonthKey(sh).slice(0, 4))))];
  const expiredTotal = usePresentation().overtime_screen?.expired_shifts_total ?? 0;
  return (
    <>
      {expired.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears)}
          amount={expiredTotal}
        >
          <ShiftsByYear shifts={expired} weeks={weeks} group="expired" />
        </ExpiredDrawer>
      )}
      <ShiftsByYear shifts={active} weeks={weeks} group="active" />
    </>
  );
};

/** Year → month → week → day panels of a list of shifts */
const ShiftsByYear: React.FC<{ shifts: ShiftData[]; weeks: WeekData[]; group: 'active' | 'expired' }> = ({
  shifts,
  weeks,
  group,
}) => {
  // Index everything once: year -> month -> week, all shifts per week, week lookup
  const { hierarchy, yearShifts, weekMap, shiftsByWeek } = useMemo(() => {
    const wm = new Map<string, WeekData>();
    weeks.forEach((w) => { wm.set(w.id, w); });
    const h: Record<string, YearMonths> = {};
    const ys: Record<string, ShiftData[]> = {};
    const sbw = new Map<string, ShiftData[]>();
    shifts.forEach((shift) => {
      const month = shiftMonthKey(shift);
      const year = month.slice(0, 4);
      const weekId = shift.assigned_week || shift.week_id;
      if (!h[year]) h[year] = {};
      if (!h[year][month]) h[year][month] = {};
      if (!h[year][month][weekId]) h[year][month][weekId] = [];
      h[year][month][weekId].push(shift);
      (ys[year] ??= []).push(shift);
      const list = sbw.get(weekId);
      if (list) list.push(shift);
      else sbw.set(weekId, [shift]);
    });
    return { hierarchy: h, yearShifts: ys, weekMap: wm, shiftsByWeek: sbw };
  }, [shifts, weeks]);

  const yearItems = Object.keys(hierarchy)
    .sort((a, b) => Number(a) - Number(b))
    .map((year) => ({
      key: year,
      label: (
        <Space>
          <span style={{ fontWeight: 'bold', fontSize: '1.1em' }}>{year}</span>
          <Tag>{countText(yearShifts[year].length, 'משמרת אחת', 'משמרות')}</Tag>
          <HoursSummaryTags hoursKey={`year:${year}:${group}`} />
        </Space>
      ),
      children: <YearContent yearData={hierarchy[year]} weekMap={weekMap} shiftsByWeek={shiftsByWeek} />,
    }));

  return <Collapse items={yearItems} />;
};
