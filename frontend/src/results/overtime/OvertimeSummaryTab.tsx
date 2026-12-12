import { useMemo, useState } from 'react';
import { Statistic, Tag, Row, Col, Typography, Collapse, Pagination, Space } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import type { ShiftData, EffectivePeriodData, PeriodMonthRecord } from '../types';
import { formatCurrency, formatHours, formatMonth, numberFormatter } from '../format';
import { type TierSummary, aggregateByTier, claimMultiplier, claimText, globalPayNote, type PeriodOvertimeSummary } from './helpers';
import { monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { TierLimitationTable } from './TierLimitationTable';
import type { PartialMonth } from '../types';

const { Title } = Typography;

/** Periods shown per page in the per-period list */
const PERIODS_PAGE_SIZE = 20;

const amountColumn = {
  title: 'סכום',
  dataIndex: 'amount',
  key: 'amount',
  render: (v: number, record: TierSummary) => {
    if (record.tier === '100%') {
      return <span className="ltr-number">{formatCurrency(v)} (לא נתבע)</span>;
    }
    return <span className="ltr-number" style={{ fontWeight: 'bold' }}>{formatCurrency(v)}</span>;
  },
};

const tierColumn = {
  title: 'דרגה',
  dataIndex: 'tier',
  key: 'tier',
  render: (tier: string, record: TierSummary) => (
    <Tag color={record.color} style={{ fontSize: '1em' }}>{tier}</Tag>
  ),
};

const claimColumn = {
  title: 'נתבע לכל שעה',
  key: 'claim',
  render: (_: unknown, record: TierSummary) => claimText(record),
};

/** Global pay: why the hour itself is claimed too */
const GlobalNote: React.FC<{ text: string }> = ({ text }) => (
  text ? <p style={{ margin: '0 0 12px', color: 'var(--c-text-2)' }}>{text}</p> : null
);

const hoursColumn = {
  title: 'שעות',
  dataIndex: 'hours',
  key: 'hours',
  render: (v: number) => <span className="ltr-number">{formatHours(v)}</span>,
};

/** Hours statistics row */
const HoursStats: React.FC<{ shiftsCount: number; summary: Pick<PeriodOvertimeSummary, 'totalHours' | 'regularHours' | 'otHours'>; prefix?: boolean }> = ({ shiftsCount, summary, prefix }) => (
  <Row gutter={[16, 16]} style={{ marginBottom: prefix ? 24 : 16 }}>
    <Col span={6}>
      <Statistic title={prefix ? 'סה״כ משמרות' : 'משמרות'} value={shiftsCount} />
    </Col>
    <Col span={6}>
      <Statistic title={prefix ? 'סה״כ שעות עבודה' : 'שעות עבודה'} value={summary.totalHours} formatter={numberFormatter(1)} />
    </Col>
    <Col span={6}>
      <Statistic title="שעות רגילות" value={summary.regularHours} formatter={numberFormatter(1)} valueStyle={{ color: 'var(--c-text-2)' }} />
    </Col>
    <Col span={6}>
      <Statistic title="שעות נוספות" value={summary.otHours} formatter={numberFormatter(1)} valueStyle={{ color: 'var(--c-warn)' }} />
    </Col>
  </Row>
);

/** Content of one period (rendered only when its panel is opened) */
const PeriodContent: React.FC<{ summary: PeriodOvertimeSummary; shiftsCount: number }> = ({ summary, shiftsCount }) => (
  <div>
    <HoursStats shiftsCount={shiftsCount} summary={summary} />
    <GlobalNote text={summary.globalNote} />
    <Table
      dataSource={summary.tierSummary}
      columns={[
        tierColumn,
        claimColumn,
        hoursColumn,
        {
          title: 'סכום לשעה',
          key: 'rate',
          render: (_: unknown, record: TierSummary) => {
            if (record.tier === '100%') return null;
            return <span className="ltr-number">{formatCurrency(claimMultiplier(record) * summary.hourlyWage)}</span>;
          },
        },
        amountColumn,
      ]}
      rowKey="key"
      pagination={false}
      size="small"
      summary={() => (
        <Table.Summary>
          <Table.Summary.Row style={{ background: 'rgba(154, 123, 47, 0.1)' }}>
            <Table.Summary.Cell index={0}><strong>סה״כ תקופה</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={1}></Table.Summary.Cell>
            <Table.Summary.Cell index={2}>
              <strong className="ltr-number">{formatHours(summary.tierSummary.reduce((sum, t) => sum + t.hours, 0))}</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={3}></Table.Summary.Cell>
            <Table.Summary.Cell index={4}>
              <strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(summary.totalClaim)}</strong>
            </Table.Summary.Cell>
          </Table.Summary.Row>
        </Table.Summary>
      )}
    />
  </div>
);

// OvertimeSummaryTab - סיכום כללי לפי תקופות
export const OvertimeSummaryTab: React.FC<{
  shifts: ShiftData[];
  totalClaim: number;
  /** Overtime amount after limitation (SSOT limitation_results) */
  afterLimitation?: number;
  effectivePeriods?: EffectivePeriodData[];
  periodMonthRecords?: PeriodMonthRecord[];
  /** Start of the general limitation window: periods wholly before it go into a greyed drawer */
  windowStart?: string;
  /** SSOT fractions of the month cut by the window start */
  partialMonths?: PartialMonth[] | null;
}> = ({
  shifts,
  totalClaim,
  afterLimitation,
  effectivePeriods = [],
  periodMonthRecords = [],
  windowStart,
  partialMonths,
}) => {
  const [page, setPage] = useState(1);

  const { shiftsByPeriod, periodSummaries } = useMemo(() => {
    // Group shifts by effective_period_id
    const byPeriod: Record<string, ShiftData[]> = {};
    shifts.forEach((shift) => {
      const epId = shift.effective_period_id;
      if (!byPeriod[epId]) byPeriod[epId] = [];
      byPeriod[epId].push(shift);
    });
    const epById = new Map(effectivePeriods.map((p) => [p.id, p]));
    const pmrsByPeriod = new Map<string, PeriodMonthRecord[]>();
    periodMonthRecords.forEach((pmr) => {
      const list = pmrsByPeriod.get(pmr.effective_period_id);
      if (list) list.push(pmr);
      else pmrsByPeriod.set(pmr.effective_period_id, [pmr]);
    });

    // Chronological order: by the earliest shift of each period
    const firstDay = (id: string) => byPeriod[id].reduce((m, sh) => (sh.assigned_day < m ? sh.assigned_day : m), byPeriod[id][0].assigned_day);
    const periodIds = Object.keys(byPeriod).sort((a, b) => firstDay(a).localeCompare(firstDay(b)) || a.localeCompare(b));
    const summaries: PeriodOvertimeSummary[] = periodIds.map((periodId) => {
      const periodShifts = byPeriod[periodId];
      const ep = epById.get(periodId);
      const pmrs = pmrsByPeriod.get(periodId) ?? [];

      // Hourly wage from first shift's pricing_breakdown
      const hourlyWage = periodShifts[0]?.pricing_breakdown?.[0]?.hourly_wage || 0;
      const salaryInputAmount = ep?.salary_amount || 0;
      const minimumApplied = pmrs.some((pmr) => pmr.minimum_applied);

      const tierSummary = aggregateByTier(periodShifts);
      const totalHours = periodShifts.reduce((sum, s) => sum + s.net_hours, 0);
      const regularHours = periodShifts.reduce((sum, s) => sum + s.regular_hours, 0);
      const otHours = periodShifts.reduce((sum, s) => sum + s.ot_tier1_hours + s.ot_tier2_hours, 0);
      const periodClaim = periodShifts.reduce((sum, s) => sum + (s.claim_amount || 0), 0);

      let completionAmount = 0;
      if (minimumApplied && hourlyWage > salaryInputAmount) {
        completionAmount = (hourlyWage - salaryInputAmount) * regularHours;
      }

      const months = pmrs.map((pmr) => pmr.month).sort((a, b) => a[0] * 100 + a[1] - (b[0] * 100 + b[1]));
      return {
        periodId,
        firstMonth: months.length > 0 ? formatMonth(months[0]) : '',
        lastMonth: months.length > 0 ? formatMonth(months[months.length - 1]) : '',
        hourlyWage,
        salaryInputAmount,
        minimumApplied,
        tierSummary,
        totalHours,
        regularHours,
        otHours,
        totalClaim: periodClaim,
        completionAmount,
        globalNote: globalPayNote(periodShifts, pmrs[0]?.salary_input_type, pmrs[0]?.daily_pay_covers_hours),
      };
    });
    return { shiftsByPeriod: byPeriod, periodSummaries: summaries };
  }, [shifts, effectivePeriods, periodMonthRecords]);

  const limitationCut = afterLimitation !== undefined && Math.abs(afterLimitation - totalClaim) >= 0.005;
  /** Limitation cut something: per tier, hours and amounts before and after it, side by side */
  const tierLimitation = limitationCut ? (
    <TierLimitationTable
      shifts={shifts}
      windowStart={windowStart}
      partialMonths={partialMonths}
      totalClaim={totalClaim}
      afterLimitation={afterLimitation}
    />
  ) : null;

  // Single period - simple display
  if (periodSummaries.length <= 1) {
    const summary = periodSummaries[0] || {
      tierSummary: aggregateByTier(shifts),
      totalHours: shifts.reduce((sum, s) => sum + s.net_hours, 0),
      regularHours: shifts.reduce((sum, s) => sum + s.regular_hours, 0),
      otHours: shifts.reduce((sum, s) => sum + s.ot_tier1_hours + s.ot_tier2_hours, 0),
      globalNote: globalPayNote(shifts, periodMonthRecords[0]?.salary_input_type, periodMonthRecords[0]?.daily_pay_covers_hours),
    };

    return (
      <div>
        <HoursStats shiftsCount={shifts.length} summary={summary} prefix />

        <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>פירוט לפי דרגה</Title>
        <GlobalNote text={summary.globalNote} />
        {tierLimitation ?? (
          <Table
            dataSource={summary.tierSummary}
            columns={[tierColumn, claimColumn, hoursColumn, amountColumn]}
            rowKey="key"
            pagination={false}
            size="small"
            summary={() => (
              <Table.Summary>
                <Table.Summary.Row style={{ background: 'rgba(154, 123, 47, 0.1)' }}>
                  <Table.Summary.Cell index={0}><strong>סה״כ</strong></Table.Summary.Cell>
                  <Table.Summary.Cell index={1}></Table.Summary.Cell>
                  <Table.Summary.Cell index={2}>
                    <strong className="ltr-number">{formatHours(summary.tierSummary.reduce((sum, t) => sum + t.hours, 0))}</strong>
                  </Table.Summary.Cell>
                  <Table.Summary.Cell index={3}>
                    <strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(totalClaim)}</strong>
                  </Table.Summary.Cell>
                </Table.Summary.Row>
              </Table.Summary>
            )}
          />
        )}
      </div>
    );
  }

  // Multiple periods - one collapsed panel per period; content is rendered only when opened.
  // Periods whose last month is wholly before the limitation window go into a greyed drawer.
  const lastMonthOf = (periodId: string): [number, number] => {
    const last = shiftsByPeriod[periodId].reduce((m, sh) => (sh.assigned_day > m ? sh.assigned_day : m), '');
    return [Number(last.slice(0, 4)), Number(last.slice(5, 7))];
  };
  const isExpired = (summary: PeriodOvertimeSummary) => monthClaimStatus(lastMonthOf(summary.periodId), windowStart) === 'excluded';
  const expiredSummaries = periodSummaries.filter(isExpired);
  const activeSummaries = periodSummaries.filter((p) => !isExpired(p));
  const periodItems = (list: PeriodOvertimeSummary[]) => list.map((summary) => {
    const idx = periodSummaries.indexOf(summary);
    return {
      key: summary.periodId,
      label: (
        <Space wrap size={[12, 4]}>
          <strong>תקופה {idx + 1}: {summary.firstMonth} — {summary.lastMonth}</strong>
          <span>שכר שעתי: {formatCurrency(summary.hourlyWage)}</span>
          {summary.globalNote && <span>שכר גלובלי</span>}
          {summary.minimumApplied && (
            <span style={{ color: 'var(--c-danger)' }}>(מינימום, קלט {formatCurrency(summary.salaryInputAmount)})</span>
          )}
          <span>שעות נוספות: <span className="ltr-number">{formatHours(summary.otHours)}</span></span>
          <strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(summary.totalClaim)}</strong>
        </Space>
      ),
      children: <PeriodContent summary={summary} shiftsCount={shiftsByPeriod[summary.periodId].length} />,
    };
  });
  const pageStart = (page - 1) * PERIODS_PAGE_SIZE;
  const pageSummaries = activeSummaries.slice(pageStart, pageStart + PERIODS_PAGE_SIZE);
  const totalShown = (
    <Space size="large" wrap style={{ justifyContent: 'center', width: '100%' }}>
      <Title level={4} style={{ color: limitationCut ? 'var(--c-text)' : 'var(--c-accent)', margin: 0 }}>
        {limitationCut ? 'סה״כ לפני התיישנות' : 'סה״כ כל התקופות'}: {formatCurrency(totalClaim)}
      </Title>
      {limitationCut && (
        <Title level={4} style={{ color: 'var(--c-accent)', margin: 0 }}>
          אחרי התיישנות: {formatCurrency(afterLimitation)}
        </Title>
      )}
    </Space>
  );
  const expiredYears = expiredSummaries.flatMap((p) => [Number(p.firstMonth.slice(-4)), lastMonthOf(p.periodId)[0]]);
  return (
    <div>
      {tierLimitation && (
        <>
          <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>פירוט לפי דרגה, כל התקופות</Title>
          <div style={{ marginBottom: 24 }}>{tierLimitation}</div>
        </>
      )}
      {expiredSummaries.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears)}
          amount={expiredSummaries.reduce((sum, p) => sum + p.totalClaim, 0)}
        >
          <Collapse items={periodItems(expiredSummaries)} />
        </ExpiredDrawer>
      )}
      <Collapse
        key={page}
        items={periodItems(pageSummaries)}
        style={{ marginBottom: 16 }}
      />

      {activeSummaries.length > PERIODS_PAGE_SIZE && (
        <Pagination
          current={page}
          pageSize={PERIODS_PAGE_SIZE}
          total={activeSummaries.length}
          onChange={setPage}
          showSizeChanger={false}
          size="small"
          style={{ marginBottom: 16, textAlign: 'center' }}
        />
      )}

      <div style={{ padding: '16px', background: 'rgba(154, 123, 47, 0.1)', borderRadius: 8, textAlign: 'center' }}>
        {totalShown}
      </div>
    </div>
  );
};
