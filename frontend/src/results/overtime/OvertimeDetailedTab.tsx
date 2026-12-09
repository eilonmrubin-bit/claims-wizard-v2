import {
  Collapse,
  Tag,
  Row,
  Col,
  Tooltip,
  Typography,
  Space,
  Alert,
} from 'antd';
import {
  CalendarOutlined,
} from '@ant-design/icons';
import type { ShiftData, WeekData } from '../types';
import { formatCurrency, formatDate, formatMonth } from '../format';
import { formatTime, formatDateTime, getClaimLabel, getTierColor, dayOfWeekFromDate, translateThresholdReason, calcHoursSummary } from './helpers';

const { Text } = Typography;

/** Display Tags for hours summary */
const HoursSummaryTags: React.FC<{ summary: ReturnType<typeof calcHoursSummary>; compact?: boolean }> = ({ summary, compact }) => (
  <>
    <Tag>{summary.regular.toFixed(1)} רגיל</Tag>
    {summary.ot1 > 0 && <Tag color="gold">{summary.ot1.toFixed(1)} ב-125%</Tag>}
    {summary.ot2 > 0 && <Tag color="orange">{summary.ot2.toFixed(1)} ב-150%</Tag>}
    {!compact && <Tag color="gold">{formatCurrency(summary.claim)}</Tag>}
  </>
);

// Single shift detail component
const ShiftDetail: React.FC<{ shift: ShiftData }> = ({ shift }) => {
  return (
    <div style={{ padding: '8px 0' }}>
      <Row gutter={16}>
        <Col span={6}>
          <Text type="secondary">זמן:</Text>
          <div className="ltr-number">{formatTime(shift.start)} - {formatTime(shift.end)}</div>
        </Col>
        <Col span={4}>
          <Text type="secondary">נטו:</Text>
          <div>{shift.net_hours.toFixed(2)} שעות</div>
        </Col>
        <Col span={4}>
          <Text type="secondary">סף:</Text>
          <div>{shift.threshold} ({translateThresholdReason(shift.threshold_reason)})</div>
        </Col>
        <Col span={5}>
          <Text type="secondary">שעות:</Text>
          <div>
            {/* Regular hours - split if rest window */}
            {(shift.non_rest_regular_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-text-2)' }}>{shift.non_rest_regular_hours.toFixed(1)} רגיל</span>
            )}
            {(shift.rest_window_regular_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-danger)' }}>{(shift.non_rest_regular_hours || 0) > 0 ? ' + ' : ''}{shift.rest_window_regular_hours.toFixed(1)} מנוחה</span>
            )}
            {/* Fallback if no split data */}
            {!(shift.non_rest_regular_hours || 0) && !(shift.rest_window_regular_hours || 0) && shift.regular_hours > 0 && (
              <span style={{ color: 'var(--c-text-2)' }}>{shift.regular_hours.toFixed(1)} רגיל</span>
            )}
            {/* OT tier 1 - split rest/non-rest */}
            {(shift.non_rest_ot_tier1_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-warn)' }}> + {shift.non_rest_ot_tier1_hours.toFixed(1)} (125%)</span>
            )}
            {(shift.rest_window_ot_tier1_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-danger)' }}> + {shift.rest_window_ot_tier1_hours.toFixed(1)} (175%)</span>
            )}
            {/* Fallback tier1 - if no split data */}
            {!(shift.non_rest_ot_tier1_hours || 0) && !(shift.rest_window_ot_tier1_hours || 0) && shift.ot_tier1_hours > 0 && (
              <span style={{ color: 'var(--c-warn)' }}> + {shift.ot_tier1_hours.toFixed(1)} (125%)</span>
            )}
            {/* OT tier 2 - split rest/non-rest */}
            {(shift.non_rest_ot_tier2_hours || 0) > 0 && (
              <span style={{ color: 'var(--c-warn)' }}> + {shift.non_rest_ot_tier2_hours.toFixed(1)} (150%)</span>
            )}
            {(shift.rest_window_ot_tier2_hours || 0) > 0 && (
              <span style={{ color: '#E74C3C' }}> + {shift.rest_window_ot_tier2_hours.toFixed(1)} (200%)</span>
            )}
            {/* Fallback tier2 - if no split data */}
            {!(shift.non_rest_ot_tier2_hours || 0) && !(shift.rest_window_ot_tier2_hours || 0) && shift.ot_tier2_hours > 0 && (
              <span style={{ color: 'var(--c-warn)' }}> + {shift.ot_tier2_hours.toFixed(1)} (150%)</span>
            )}
          </div>
        </Col>
        <Col span={5}>
          <Text type="secondary">לתביעה:</Text>
          <div className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
            {formatCurrency(shift.claim_amount || 0)}
          </div>
        </Col>
      </Row>

      {/* Pricing breakdown */}
      {shift.pricing_breakdown && shift.pricing_breakdown.length > 0 && (
        <div style={{ marginTop: 8, padding: '8px 12px', background: 'var(--c-surface-2)', borderRadius: 4 }}>
          <Text type="secondary" style={{ fontSize: '0.85em' }}>פירוט תמחור:</Text>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 4 }}>
            {shift.pricing_breakdown
              .filter((item) => item.claim_amount !== 0)
              .map((item, idx) => (
                <Tag key={idx} color={getTierColor(item.tier, item.in_rest)} style={{ marginBottom: 4 }}>
                  {item.hours.toFixed(2)}ש׳ × {formatCurrency(item.hourly_wage)} × {item.unpaid_base ? `${Math.round(item.claim_multiplier * 100)}%` : getClaimLabel(item.tier, item.in_rest)}
                  {item.in_rest && ' (מנוחה)'}
                  {item.unpaid_base && ' (לא שולם בשכר היומי)'}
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
  // Group shifts by assigned_day (current month shifts)
  const shiftsByDate: Record<string, ShiftData[]> = {};
  shifts.forEach((shift) => {
    if (!shiftsByDate[shift.assigned_day]) shiftsByDate[shift.assigned_day] = [];
    shiftsByDate[shift.assigned_day].push(shift);
  });

  // Find ghost days (shifts from other months in the same week)
  const ghostDays: Record<string, { shifts: ShiftData[]; monthName: string }> = {};
  if (allWeekShifts && currentMonth) {
    allWeekShifts.forEach((shift) => {
      const assignedDate = new Date(shift.assigned_day);
      const shiftMonth = `${assignedDate.getFullYear()}-${(assignedDate.getMonth() + 1).toString().padStart(2, '0')}`;
      if (shiftMonth !== currentMonth) {
        if (!ghostDays[shift.assigned_day]) {
          ghostDays[shift.assigned_day] = {
            shifts: [],
            monthName: formatMonth([assignedDate.getFullYear(), assignedDate.getMonth() + 1]),
          };
        }
        ghostDays[shift.assigned_day].shifts.push(shift);
      }
    });
  }

  // Combine and sort all dates (current + ghost)
  const allDates = [...new Set([...Object.keys(shiftsByDate), ...Object.keys(ghostDays)])].sort();

  const dayItems = allDates.map((date) => {
    const isGhost = !shiftsByDate[date];
    const dayShifts = shiftsByDate[date] || [];
    const ghostInfo = ghostDays[date];
    const dayOfWeek = dayOfWeekFromDate(date);

    if (isGhost && ghostInfo) {
      // Ghost day - show grayed out
      return {
        key: date,
        label: (
          <Tooltip title={`יום זה שייך לחודש ${ghostInfo.monthName}`}>
            <Space style={{ opacity: 0.5, color: 'var(--c-text-2)' }}>
              <CalendarOutlined />
              <span style={{ fontWeight: 500 }}>{dayOfWeek}</span>
              <span className="ltr-number">{formatDate(date)}</span>
              <Tag color="default">{ghostInfo.shifts.length} משמרות</Tag>
              <Tag color="default">{ghostInfo.monthName}</Tag>
            </Space>
          </Tooltip>
        ),
        children: null,
        collapsible: 'disabled' as const,
      };
    }

    // Normal day
    return {
      key: date,
      label: (
        <Space>
          <CalendarOutlined />
          <span style={{ fontWeight: 500 }}>{dayOfWeek}</span>
          <span className="ltr-number">{formatDate(date)}</span>
          <Tag>{dayShifts.length} משמרות</Tag>
          <HoursSummaryTags summary={calcHoursSummary(dayShifts)} />
        </Space>
      ),
      children: <DayCollapseItem date={date} shifts={dayShifts} />,
    };
  });

  return (
    <div>
      {/* Week info */}
      <div style={{ marginBottom: 16, padding: '12px 16px', background: 'rgba(154, 123, 47, 0.05)', borderRadius: 8 }}>
        <Row gutter={16}>
          <Col span={6}>
            <Text type="secondary">סוג שבוע:</Text>
            <div>
              <Tag color={week.week_type === 5 ? 'green' : 'blue'}>{week.week_type} ימים</Tag>
              {week.is_partial && <Tag color="purple">שבוע חלקי</Tag>}
            </div>
          </Col>
          <Col span={6}>
            <Text type="secondary">ימי עבודה:</Text>
            <div>{week.distinct_work_days}</div>
          </Col>
          <Col span={6}>
            <Text type="secondary">שעות רגילות:</Text>
            <div>{week.total_regular_hours?.toFixed(1) || 0}</div>
          </Col>
          <Col span={6}>
            <Text type="secondary">ש״נ שבועי:</Text>
            <div style={{ color: week.weekly_ot_hours > 0 ? 'var(--c-warn)' : undefined }}>
              {week.weekly_ot_hours?.toFixed(1) || 0}
            </div>
          </Col>
        </Row>

        {/* Rest window info - only show if there's work in rest window */}
        {week.rest_window_work_hours > 0 && (
          <Row gutter={16} style={{ marginTop: 12, padding: '8px 12px', background: 'var(--c-danger-bg)', borderRadius: 8 }}>
            <Col span={24} style={{ marginBottom: 8 }}>
              <Text strong style={{ color: 'var(--c-danger)' }}>
                ⚠ עבודה בחלון מנוחה (36 שעות)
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
              <div style={{ color: 'var(--c-danger)', fontWeight: 'bold' }}>
                {week.rest_window_work_hours.toFixed(1)}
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

// OvertimeDetailedTab - פירוט מלא
export const OvertimeDetailedTab: React.FC<{ shifts: ShiftData[]; weeks: WeekData[] }> = ({
  shifts,
  weeks,
}) => {
  // Create week lookup
  const weekMap: Record<string, WeekData> = {};
  weeks.forEach((w) => { weekMap[w.id] = w; });

  // Group shifts by year → month → week
  const hierarchy: Record<number, Record<string, Record<string, ShiftData[]>>> = {};

  shifts.forEach((shift) => {
    const assignedDate = new Date(shift.assigned_day);
    const year = assignedDate.getFullYear();
    const month = `${year}-${(assignedDate.getMonth() + 1).toString().padStart(2, '0')}`;
    const weekId = shift.assigned_week || shift.week_id;

    if (!hierarchy[year]) hierarchy[year] = {};
    if (!hierarchy[year][month]) hierarchy[year][month] = {};
    if (!hierarchy[year][month][weekId]) hierarchy[year][month][weekId] = [];
    hierarchy[year][month][weekId].push(shift);
  });

  // Build year items (ascending chronological order)
  const yearItems = Object.keys(hierarchy)
    .sort((a, b) => parseInt(a) - parseInt(b))
    .map((year) => {
      const yearData = hierarchy[parseInt(year)];
      const yearShifts = Object.values(yearData).flatMap((m) => Object.values(m).flat());

      // Build month items (ascending chronological order)
      const monthItems = Object.keys(yearData)
        .sort((a, b) => a.localeCompare(b))
        .map((month) => {
          const monthData = yearData[month];
          const monthShifts = Object.values(monthData).flat();
          const monthName = formatMonth([parseInt(month.split('-')[0]), parseInt(month.split('-')[1])]);

          // Build week items (ascending chronological order by start_date)
          const weekItems = Object.keys(monthData)
            .sort((a, b) => {
              const weekA = weekMap[a];
              const weekB = weekMap[b];
              if (!weekA || !weekB) return 0;
              return new Date(weekA.start_date).getTime() - new Date(weekB.start_date).getTime();
            })
            .map((weekId) => {
              const weekShifts = monthData[weekId];
              const week = weekMap[weekId];

              // Get ALL shifts in this week (from all months) for ghost days
              const allWeekShifts = shifts.filter((s) => (s.assigned_week || s.week_id) === weekId);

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
                        <Tag color={week.week_type === 5 ? 'green' : 'blue'}>{week.week_type} ימים</Tag>
                      </>
                    )}
                    {week?.is_partial && <Tag color="purple">שבוע חלקי</Tag>}
                    <Tag>{weekShifts.length} משמרות</Tag>
                    <HoursSummaryTags summary={calcHoursSummary(weekShifts)} />
                  </Space>
                ),
                children: week ? (
                  <WeekCollapseContent week={week} shifts={weekShifts} allWeekShifts={allWeekShifts} currentMonth={month} />
                ) : (
                  <div>{weekShifts.map((s) => <ShiftDetail key={s.id} shift={s} />)}</div>
                ),
              };
            });

          return {
            key: month,
            label: (
              <Space>
                <span>{monthName}</span>
                <Tag>{monthShifts.length} משמרות</Tag>
                <HoursSummaryTags summary={calcHoursSummary(monthShifts)} />
              </Space>
            ),
            children: <Collapse items={weekItems} />,
          };
        });

      return {
        key: year,
        label: (
          <Space>
            <span style={{ fontWeight: 'bold', fontSize: '1.1em' }}>{year}</span>
            <Tag>{yearShifts.length} משמרות</Tag>
            <HoursSummaryTags summary={calcHoursSummary(yearShifts)} />
          </Space>
        ),
        children: <Collapse items={monthItems} />,
      };
    });

  return <Collapse items={yearItems} />;
};
