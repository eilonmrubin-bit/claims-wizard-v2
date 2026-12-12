import { Card, Collapse, Tag, Tooltip, Space, Alert, Row, Col, Statistic } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  GiftOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import type { HolidayEntry, HolidayYearResult, HolidaysResult, LimitationWindow, LimitationRightResult } from '../types';
import { countText, formatCurrency, formatDate, moneyFormatter, translateDayOfWeek, PATTERN_HOLIDAY_NOTE } from '../format';
import { ClaimAmount, ClaimStatusIcon, ClaimTag, PartialNotes } from '../ClaimStatus';
import { rangeClaimStatus } from '../limitationStatus';
import type { ClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';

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
  // Not entitled: the reason is written out, not hidden in a tooltip
  const renderEntitlement = (entry: HolidayEntry) => {
    if (entry.entitled && !entry.excluded) {
      return <Tag color="gold" icon={<CheckCircleOutlined />}>זכאי</Tag>;
    }
    const reason = !entry.employed_on_date ? 'לא הועסק בתאריך החג' : entry.exclude_reason;
    return (
      <span>
        <Tag color="default">לא זכאי</Tag>
        {reason && <span style={{ color: 'var(--c-text-2)', fontSize: '0.92em' }}>{reason}</span>}
      </span>
    );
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
      render: (_: unknown, record: HolidayEntry) => renderEntitlement(record),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>ערך יום</span>,
      dataIndex: 'day_value',
      key: 'day_value',
      render: (v: number | undefined) => v ? <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatCurrency(v)}</span> : <span style={{ color: 'var(--c-text)' }}>-</span>,
    },
  ];

  const windowStart = generalWindow?.effective_window_start;
  const yearStatus = (year: HolidayYearResult): ClaimStatus => {
    const byDate = windowStart ? rangeClaimStatus(`${year.year}-01-01`, `${year.year}-12-31`, windowStart) : 'claimable';
    if (byDate !== 'partial') return byDate;
    // A year cut by the window: the SSOT claimed part decides (no holiday after the window = excluded)
    const claimed = year.claimable_claim;
    if (claimed == null) return 'partial';
    if (claimed <= 0.005 && year.total_claim > 0) return 'excluded';
    if (Math.abs(claimed - year.total_claim) < 0.005) return 'claimable';
    return 'partial';
  };
  const isHolidayExpired = (h: HolidayEntry) => !!windowStart && !!h.gregorian_date && h.gregorian_date < windowStart;

  // Separate years into excluded (expired) and claimable
  const excludedYears = holidays.per_year.filter((year) => yearStatus(year) === 'excluded');
  const claimableYears = holidays.per_year.filter((year) => yearStatus(year) !== 'excluded');

  // Calculate total excluded amount for the drawer header
  const totalExcludedAmount = excludedYears.reduce((sum, y) => sum + y.total_claim, 0);

  const excludedYearsRange = yearsRange(excludedYears.map((y) => y.year));

  const holidayTable = (rows: HolidayEntry[]) => (
    <Table
      dataSource={rows}
      columns={holidayColumns}
      rowKey="name"
      pagination={false}
      size="small"
      rowClassName={(record) =>
        record.name === 'יום בחירה' ? 'election-day-row' : ''
      }
    />
  );

  const createYearItem = (year: HolidayYearResult, excluded: boolean) => {
    // Check if all employed holidays in this year are before_seniority
    const employedHolidays = year.holidays.filter((h) => h.employed_on_date);
    const allBeforeSeniority = employedHolidays.length > 0 &&
      employedHolidays.every((h) => h.before_seniority);
    const hasEntitledDays = year.total_entitled_days > 0;
    const status = excluded ? 'excluded' : yearStatus(year);
    const partial = status === 'partial';

    const rows: HolidayEntry[] = [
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
      } as HolidayEntry] : []),
    ];
    // Holidays of a partly time-barred year that fell before the window: closed, greyed drawer
    const expiredRows = partial ? rows.filter(isHolidayExpired) : [];
    const activeRows = partial ? rows.filter(h => !isHolidayExpired(h)) : rows;

    return {
      key: String(year.year),
      label: (
        <Space>
          <ClaimStatusIcon status={status} />
          <span style={{ color: excluded ? 'var(--c-text-2)' : undefined }}>{year.year}</span>
          <Tag color={hasEntitledDays && !excluded ? 'gold' : 'default'}>
            {countText(year.total_entitled_days, 'יום זכאות אחד', 'ימי זכאות')}
          </Tag>
          <ClaimAmount amount={year.total_claim} status={status} claimed={year.claimable_claim} />
        </Space>
      ),
      className: excluded ? 'row-excluded' : '',
      children: (
        <div>
          {allBeforeSeniority && (
            <Alert
              message={`טרם השלמת ${holidays.gate_count ?? 3} חודשי ותק`}
              description={`כל החגים בשנה זו חלו לפני שהעובד השלים ${holidays.gate_count ?? 3} חודשי ותק אצל הנתבע.`}
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
            />
          )}
          {expiredRows.length > 0 && (
            <ExpiredDrawer range={`לפני ${formatDate(windowStart)}`}
              amount={expiredRows.reduce((sum, h) => sum + (h.claim_amount ?? 0), 0)}>
              {holidayTable(expiredRows)}
            </ExpiredDrawer>
          )}
          {(activeRows.length > 0 || expiredRows.length === 0) && holidayTable(activeRows)}
          {(year.temp_pay_months?.length ?? 0) > 0 && (
            <div style={{ marginTop: 12, fontSize: 13 }}>
              <div style={{ fontWeight: 500, marginBottom: 4 }}>
                עובד זמני (לפני תום {holidays.gate_count ?? 6} חודשים): 2% מהשכר החודשי במקום ימי חג
              </div>
              {year.temp_pay_months!.map((t) => (
                <div key={`${t.month[0]}-${t.month[1]}`}>
                  <span className="ltr-number">{String(t.month[1]).padStart(2, '0')}/{t.month[0]}</span>
                  {': 2% × '}<span className="ltr-number">{formatCurrency(t.monthly_wage)}</span>
                  {' = '}<span className="ltr-number">{formatCurrency(t.amount)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      ),
    };
  };

  // Create items for excluded and claimable years
  const excludedYearItems = excludedYears.map((y) => createYearItem(y, true));
  const claimableYearItems = claimableYears.map((y) => createYearItem(y, false));
  const partialYears = claimableYears.filter(y => yearStatus(y) === 'partial' && y.claimable_claim != null);

  return (
    <Card
      title={
        <Space>
          <GiftOutlined />
          <span>דמי חגים — פירוט שנתי</span>
          <LegalSourceTip topic="holidays" />
          <ClaimTag amount={claimAmount ?? limitation?.claimable_amount ?? holidays.grand_total_claim} />
        </Space>
      }
      className="results-card"
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic title="ימי זכאות (לפני התיישנות)" value={holidays.grand_total_days} />
        </Col>
        <Col span={8}>
          <Statistic title="שווי לפני התיישנות" value={holidays.grand_total_claim} formatter={moneyFormatter} suffix="₪" />
        </Col>
        <Col span={8}>
          <Statistic title="שווי אחרי התיישנות" value={limitation?.claimable_amount ?? holidays.grand_total_claim}
            formatter={moneyFormatter} suffix="₪" valueStyle={{ color: 'var(--c-ok)' }} />
        </Col>
      </Row>

      {/* Time-barred years: closed, greyed drawer */}
      {excludedYearItems.length > 0 && (
        <ExpiredDrawer
          range={excludedYearsRange}
          amount={totalExcludedAmount}
          extra={<Tag color="default">{countText(excludedYears.reduce((s, y) => s + y.total_entitled_days, 0), 'יום זכאות אחד', 'ימי זכאות')}</Tag>}
        >
          <Collapse items={excludedYearItems} />
        </ExpiredDrawer>
      )}

      {/* Claimable years section */}
      <Collapse items={claimableYearItems} />
      <PartialNotes
        windowStart={windowStart}
        rows={partialYears.map(y => ({
          label: `שנת ${y.year}`,
          claimed: y.claimable_claim as number,
          full: y.total_claim,
          claimedWhat: `נתבעים רק החגים שחלו מתאריך זה ואילך${y.election_day_entitled ? ', ויום הבחירה באופן יחסי' : ''}`,
        }))}
      />
    </Card>
  );
};
