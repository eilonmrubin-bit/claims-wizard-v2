import { useMemo, useState } from 'react';
import { Statistic, Tag, Row, Col, Typography, Collapse, Pagination, Space } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import type { ShiftData, EffectivePeriodData, PeriodMonthRecord } from '../types';
import { formatCurrency, formatHours, formatMonth, numberFormatter } from '../format';
import { type TierSummary, claimText, globalPayNote, youthNote, tierRows, type PeriodOvertimeSummary } from './helpers';
import { usePresentation } from '../presentationContext';
import type { OtPeriodData } from '../presentationTypes';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { TierLimitationTable } from './TierLimitationTable';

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
            return <span className="ltr-number">{formatCurrency(record.hourClaim)}</span>;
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
              <strong className="ltr-number">{formatHours(summary.tierHours)}</strong>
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
}> = ({
  shifts,
  totalClaim,
  afterLimitation,
  effectivePeriods: _effectivePeriods,
  periodMonthRecords = [],
}) => {
  const [page, setPage] = useState(1);

  // Every figure from SSOT layer 8 (presentation.overtime_screen); the shifts only for the global-pay note
  const ot = usePresentation().overtime_screen;
  const { periodSummaries } = useMemo(() => {
    const byPeriod: Record<string, ShiftData[]> = {};
    shifts.forEach((shift) => {
      (byPeriod[shift.effective_period_id] ??= []).push(shift);
    });
    const pmrsByPeriod = new Map<string, PeriodMonthRecord[]>();
    periodMonthRecords.forEach((pmr) => {
      const list = pmrsByPeriod.get(pmr.effective_period_id);
      if (list) list.push(pmr);
      else pmrsByPeriod.set(pmr.effective_period_id, [pmr]);
    });
    const summaries: PeriodOvertimeSummary[] = (ot?.periods ?? []).map((p: OtPeriodData) => {
      const pmrs = pmrsByPeriod.get(p.period_id) ?? [];
      return {
        periodId: p.period_id,
        firstMonth: p.first_month ? formatMonth(p.first_month) : '',
        lastMonth: p.last_month ? formatMonth(p.last_month) : '',
        hourlyWage: p.hourly_wage,
        salaryInputAmount: p.salary_input,
        minimumApplied: p.minimum_applied,
        tierSummary: tierRows(p.tiers),
        totalHours: p.total_hours,
        regularHours: p.regular_hours,
        otHours: p.ot_hours,
        totalClaim: p.total_claim,
        completionAmount: p.completion_amount,
        shiftsCount: p.shifts,
        tierHours: p.tier_hours,
        status: p.status,
        lastYear: p.last_shift_month?.[0] ?? 0,
        globalNote: globalPayNote(byPeriod[p.period_id] ?? [], pmrs[0]?.salary_input_type, pmrs[0]?.daily_pay_covers_hours),
      };
    });
    return { periodSummaries: summaries };
  }, [shifts, periodMonthRecords, ot]);

  const limitationCut = afterLimitation !== undefined && Math.abs(afterLimitation - totalClaim) >= 0.005;
  /** Limitation cut something: per tier, hours and amounts before and after it, side by side */
  const tierLimitation = limitationCut ? (
    <TierLimitationTable
      rows={tierRows(ot?.total.tiers ?? [])}
      totalHours={ot?.total.tier_hours ?? 0}
      hoursAfter={ot?.total.tier_hours_after ?? 0}
      totalClaim={totalClaim}
      afterLimitation={afterLimitation}
    />
  ) : null;

  // Single period - simple display
  if (periodSummaries.length <= 1) {
    const summary = periodSummaries[0] || {
      tierSummary: tierRows(ot?.total.tiers ?? []),
      totalHours: ot?.total.total_hours ?? 0,
      regularHours: ot?.total.regular_hours ?? 0,
      otHours: ot?.total.ot_hours ?? 0,
      tierHours: ot?.total.tier_hours ?? 0,
      globalNote: globalPayNote(shifts, periodMonthRecords[0]?.salary_input_type, periodMonthRecords[0]?.daily_pay_covers_hours),
    };

    return (
      <div>
        <HoursStats shiftsCount={shifts.length} summary={summary} prefix />

        <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>פירוט לפי דרגה</Title>
        <GlobalNote text={youthNote(shifts)} />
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
                    <strong className="ltr-number">{formatHours(summary.tierHours)}</strong>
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
  const isExpired = (summary: PeriodOvertimeSummary) => summary.status === 'excluded';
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
      children: <PeriodContent summary={summary} shiftsCount={summary.shiftsCount} />,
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
  const expiredYears = expiredSummaries.flatMap((p) => [Number(p.firstMonth.slice(-4)), p.lastYear]);
  return (
    <div>
      <GlobalNote text={youthNote(shifts)} />
      {tierLimitation && (
        <>
          <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>פירוט לפי דרגה, כל התקופות</Title>
          <div style={{ marginBottom: 24 }}>{tierLimitation}</div>
        </>
      )}
      {expiredSummaries.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears)}
          amount={ot?.expired_total ?? 0}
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
