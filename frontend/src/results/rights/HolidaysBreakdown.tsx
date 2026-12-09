import { Card, Collapse, Tag, Tooltip, Space, Alert } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  ClockCircleOutlined,
  GiftOutlined,
  WarningOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import type { HolidayEntry, HolidayYearResult, HolidaysResult, LimitationWindow, LimitationRightResult } from '../types';
import { countText, formatCurrency, formatDate, translateDayOfWeek, PATTERN_HOLIDAY_NOTE } from '../format';
import { ClaimTag } from '../ClaimStatus';
import { rangeClaimStatus } from '../limitationStatus';

// ============================================================================
// ד. HolidaysBreakdown - פירוט דמי חגים
// ============================================================================

interface HolidaysBreakdownProps {
  holidays: HolidaysResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
  filingDate?: string;
  /** Claimed amount (after limitation and deductions) from claim_summary */
  claimAmount?: number;
}

export const HolidaysBreakdown: React.FC<HolidaysBreakdownProps> = ({ holidays, limitation, generalWindow, filingDate: _filingDate, claimAmount }) => {
  // Helper: check if a year is within the limitation window
  const isYearClaimable = (year: number): boolean => {
    if (!generalWindow?.effective_window_start) return true;
    // Dec 31 of the year is on or after the window start
    return rangeClaimStatus(`${year}-01-01`, `${year}-12-31`, generalWindow.effective_window_start) !== 'excluded';
  };

  const renderEntitlement = (entry: HolidayEntry) => {
    if (!entry.employed_on_date) {
      return <Tag color="default">לא הועסק</Tag>;
    }
    if (entry.excluded) {
      return (
        <Tooltip title={entry.exclude_reason}>
          <Tag color="orange" icon={<WarningOutlined />}>מוחרג</Tag>
        </Tooltip>
      );
    }
    if (entry.entitled) {
      return <Tag color="green" icon={<CheckCircleOutlined />}>זכאי</Tag>;
    }
    return <Tag color="default">לא זכאי</Tag>;
  };

  const holidayColumns = [
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>שם</span>,
      dataIndex: 'name',
      key: 'name',
      render: (v: string, record: HolidayEntry) => (
        <span style={{ color: 'var(--c-text)' }}>
          {v}
          {record.removed_from_pattern && (
            <Tooltip title={PATTERN_HOLIDAY_NOTE}>
              <Tag color="blue" style={{ marginInlineStart: 6 }}>לא נספר כיום עבודה</Tag>
            </Tooltip>
          )}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>תאריך עברי</span>,
      dataIndex: 'hebrew_date',
      key: 'hebrew_date',
      render: (v: string) => <span style={{ color: 'var(--c-text)' }}>{v}</span>,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>תאריך לועזי</span>,
      dataIndex: 'gregorian_date',
      key: 'gregorian_date',
      render: (d: string) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {d ? formatDate(d) : '—'}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>יום</span>,
      dataIndex: 'day_of_week',
      key: 'day_of_week',
      render: (d: string) => (
        <span style={{ color: 'var(--c-text)' }}>
          {d === '—' ? '—' : translateDayOfWeek(d)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>שבוע</span>,
      dataIndex: 'week_type',
      key: 'week_type',
      render: (w: number | undefined) => (
        <span style={{ color: 'var(--c-text)' }}>
          {w == null ? '—' : `${w} ימים`}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>זכאות</span>,
      key: 'entitlement',
      render: (_: unknown, record: HolidayEntry) => {
        if (record.exclude_reason) {
          return (
            <Tooltip title={record.exclude_reason}>
              {renderEntitlement(record)}
            </Tooltip>
          );
        }
        return renderEntitlement(record);
      },
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>ערך יום</span>,
      dataIndex: 'day_value',
      key: 'day_value',
      render: (v: number | undefined) => v ? <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatCurrency(v)}</span> : <span style={{ color: 'var(--c-text)' }}>-</span>,
    },
  ];

  // Separate years into excluded (expired) and claimable
  const excludedYears = holidays.per_year.filter((year) => !isYearClaimable(year.year));
  const claimableYears = holidays.per_year.filter((year) => isYearClaimable(year.year));

  // Calculate total excluded amount for the drawer header
  const totalExcludedAmount = excludedYears.reduce((sum, y) => sum + y.total_claim, 0);

  // Format the excluded years range nicely
  const formatExcludedYearsRange = (): string => {
    if (excludedYears.length === 0) return '';
    if (excludedYears.length === 1) {
      // Just one year - show only the year number
      return `${excludedYears[0].year}`;
    }
    const firstYear = excludedYears[0].year;
    const lastYear = excludedYears[excludedYears.length - 1].year;
    if (firstYear === lastYear) {
      return `${firstYear}`;
    }
    return `${firstYear}–${lastYear}`;
  };
  const excludedYearsRange = formatExcludedYearsRange();

  const createYearItem = (year: HolidayYearResult, excluded: boolean) => {
    // Check if all employed holidays in this year are before_seniority
    const employedHolidays = year.holidays.filter((h) => h.employed_on_date);
    const allBeforeSeniority = employedHolidays.length > 0 &&
      employedHolidays.every((h) => h.before_seniority);
    const hasEntitledDays = year.total_entitled_days > 0;

    return {
      key: String(year.year),
      label: (
        <Space>
          {excluded
            ? <Tooltip title="מחוץ לחלון ההתיישנות — התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>
            : <Tooltip title="בתוך חלון ההתיישנות — ניתן לתבוע"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>
          }
          <span style={{ color: excluded ? 'var(--c-text-2)' : undefined }}>{year.year}</span>
          <Tag color={hasEntitledDays && !excluded ? 'green' : 'default'}>
            {year.total_entitled_days} ימים
          </Tag>
          <span
            className="ltr-number"
            style={{
              color: excluded ? 'var(--c-text-2)' : undefined,
              textDecoration: excluded ? 'line-through' : 'none',
            }}
          >
            {formatCurrency(year.total_claim)}
          </span>
        </Space>
      ),
      className: excluded ? 'row-excluded' : '',
      children: (
        <div>
          {allBeforeSeniority && (
            <Alert
              message="טרם השלמת 3 חודשי ותק"
              description="כל החגים בשנה זו היו לפני השלמת 3 חודשי ותק אצל הנתבע"
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
            />
          )}
          <Table
            dataSource={[
              ...year.holidays,
              // Add election day as the last row (only if entitled)
              ...(year.election_day_entitled ? [{
                name: 'יום בחירה',
                hebrew_date: '—',
                gregorian_date: '',
                employed_on_date: true,
                before_seniority: false,
                day_of_week: '—',
                week_type: undefined,  // Mark as election day, not a regular week_type
                is_rest_day: false,
                is_eve_of_rest: false,
                excluded: false,
                exclude_reason: undefined,
                entitled: true,
                day_value: year.election_day_value ?? undefined,
                claim_amount: year.election_day_value ?? undefined,
              }] : []),
            ]}
            columns={holidayColumns}
            rowKey="name"
            pagination={false}
            size="small"
            rowClassName={(record) =>
              record.name === 'יום בחירה' ? 'election-day-row' : ''
            }
          />
        </div>
      ),
    };
  };

  // Create items for excluded and claimable years
  const excludedYearItems = excludedYears.map((y) => createYearItem(y, true));
  const claimableYearItems = claimableYears.map((y) => createYearItem(y, false));

  return (
    <Card
      title={
        <Space>
          <GiftOutlined />
          <span>דמי חגים — פירוט שנתי</span>
          <Tag color="gold">{countText(holidays.grand_total_days, 'יום אחד', 'ימים')}</Tag>
          <ClaimTag amount={claimAmount ?? limitation?.claimable_amount ?? holidays.grand_total_claim} />
        </Space>
      }
      className="results-card"
    >
      {/* Expired years section - collapsed by default */}
      {excludedYearItems.length > 0 && (
        <Collapse
          style={{ marginBottom: 16 }}
          items={[{
            key: 'excluded-years',
            label: (
              <Space>
                <ClockCircleOutlined style={{ color: 'var(--c-danger)' }} />
                <span style={{ color: 'var(--c-text-2)' }}>תקופה שהתיישנה: {excludedYearsRange}</span>
                <Tag color="default">{countText(excludedYears.reduce((s, y) => s + y.total_entitled_days, 0), 'יום אחד', 'ימים')}</Tag>
                <span className="ltr-number" style={{ color: 'var(--c-text-2)', textDecoration: 'line-through' }}>
                  {formatCurrency(totalExcludedAmount)}
                </span>
              </Space>
            ),
            children: (
              <div style={{ opacity: 0.7 }}>
                <Collapse items={excludedYearItems} />
              </div>
            ),
          }]}
        />
      )}

      {/* Claimable years section */}
      <Collapse items={claimableYearItems} />
    </Card>
  );
};
