import {
  Table,
  Statistic,
  Tag,
  Row,
  Col,
  Typography,
} from 'antd';
import type { ShiftData, EffectivePeriodData, PeriodMonthRecord } from '../types';
import { formatCurrency, formatMonth } from '../format';
import { type TierSummary, aggregateByTier, type PeriodOvertimeSummary } from './helpers';

const { Title } = Typography;

// OvertimeSummaryTab - סיכום כללי לפי תקופות
export const OvertimeSummaryTab: React.FC<{
  shifts: ShiftData[];
  totalClaim: number;
  effectivePeriods?: EffectivePeriodData[];
  periodMonthRecords?: PeriodMonthRecord[];
}> = ({
  shifts,
  totalClaim,
  effectivePeriods = [],
  periodMonthRecords = [],
}) => {
  // Group shifts by effective_period_id
  const shiftsByPeriod: Record<string, ShiftData[]> = {};
  shifts.forEach((shift) => {
    const epId = shift.effective_period_id;
    if (!shiftsByPeriod[epId]) shiftsByPeriod[epId] = [];
    shiftsByPeriod[epId].push(shift);
  });

  const periodIds = Object.keys(shiftsByPeriod).sort();
  const hasMutiplePeriods = periodIds.length > 1;

  // Build period summaries
  const periodSummaries: PeriodOvertimeSummary[] = periodIds.map((periodId) => {
    const periodShifts = shiftsByPeriod[periodId];
    const ep = effectivePeriods.find((p) => p.id === periodId);
    const pmrs = periodMonthRecords.filter((pmr) => pmr.effective_period_id === periodId);

    // Get hourly wage from first shift's pricing_breakdown
    let hourlyWage = 0;
    if (periodShifts[0]?.pricing_breakdown?.[0]?.hourly_wage) {
      hourlyWage = periodShifts[0].pricing_breakdown[0].hourly_wage;
    }

    // Get salary input amount from effective period
    const salaryInputAmount = ep?.salary_amount || 0;

    // Check if minimum was applied for any month in this period
    const minimumApplied = pmrs.some((pmr) => pmr.minimum_applied);

    // Calculate tier summary
    const tierSummary = aggregateByTier(periodShifts);
    const totalHours = periodShifts.reduce((sum, s) => sum + s.net_hours, 0);
    const regularHours = periodShifts.reduce((sum, s) => sum + s.regular_hours, 0);
    const otHours = periodShifts.reduce((sum, s) => sum + s.ot_tier1_hours + s.ot_tier2_hours, 0);
    const periodClaim = periodShifts.reduce((sum, s) => sum + (s.claim_amount || 0), 0);

    // Calculate completion amount if minimum was applied
    let completionAmount = 0;
    if (minimumApplied && hourlyWage > salaryInputAmount) {
      const gap = hourlyWage - salaryInputAmount;
      completionAmount = gap * regularHours;
    }

    // Get first and last months
    const months = pmrs.map((pmr) => pmr.month).sort((a, b) => a[0] * 100 + a[1] - (b[0] * 100 + b[1]));
    const firstMonth = months.length > 0 ? formatMonth(months[0]) : '';
    const lastMonth = months.length > 0 ? formatMonth(months[months.length - 1]) : '';

    return {
      periodId,
      firstMonth,
      lastMonth,
      hourlyWage,
      salaryInputAmount,
      minimumApplied,
      tierSummary,
      totalHours,
      regularHours,
      otHours,
      totalClaim: periodClaim,
      completionAmount,
    };
  });

  // Single period - simple display (like before)
  if (!hasMutiplePeriods) {
    const summary = periodSummaries[0] || {
      tierSummary: aggregateByTier(shifts),
      totalHours: shifts.reduce((sum, s) => sum + s.net_hours, 0),
      regularHours: shifts.reduce((sum, s) => sum + s.regular_hours, 0),
      otHours: shifts.reduce((sum, s) => sum + s.ot_tier1_hours + s.ot_tier2_hours, 0),
      totalClaim,
      minimumApplied: false,
      completionAmount: 0,
      hourlyWage: 0,
      salaryInputAmount: 0,
    };

    return (
      <div>
        {/* Overall stats */}
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col span={6}>
            <Statistic title="סה״כ משמרות" value={shifts.length} />
          </Col>
          <Col span={6}>
            <Statistic title="סה״כ שעות עבודה" value={summary.totalHours.toFixed(1)} />
          </Col>
          <Col span={6}>
            <Statistic title="שעות רגילות" value={summary.regularHours.toFixed(1)} valueStyle={{ color: 'var(--c-text-2)' }} />
          </Col>
          <Col span={6}>
            <Statistic title="שעות נוספות" value={summary.otHours.toFixed(1)} valueStyle={{ color: 'var(--c-warn)' }} />
          </Col>
        </Row>

        {/* Tier breakdown */}
        <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>פירוט לפי דרגה</Title>
        <Table
          dataSource={summary.tierSummary}
          columns={[
            {
              title: 'דרגה',
              dataIndex: 'tier',
              key: 'tier',
              render: (tier: string, record: TierSummary) => (
                <Tag color={record.color} style={{ fontSize: '1em' }}>{tier}</Tag>
              ),
            },
            {
              title: 'שעות',
              dataIndex: 'hours',
              key: 'hours',
              render: (v: number) => <span className="ltr-number">{v.toFixed(1)}</span>,
            },
            {
              title: 'סכום לתביעה',
              dataIndex: 'amount',
              key: 'amount',
              render: (v: number, record: TierSummary) => {
                if (record.tier === '100%') {
                  return <span className="ltr-number">{formatCurrency(v)} (לא נתבע)</span>;
                }
                return <span className="ltr-number" style={{ fontWeight: 'bold' }}>{formatCurrency(v)}</span>;
              },
            },
          ]}
          rowKey="tier"
          pagination={false}
          size="small"
          summary={() => (
            <Table.Summary fixed>
              <Table.Summary.Row style={{ background: 'rgba(154, 123, 47, 0.1)' }}>
                <Table.Summary.Cell index={0}><strong>סה״כ</strong></Table.Summary.Cell>
                <Table.Summary.Cell index={1}>
                  <strong className="ltr-number">{summary.tierSummary.reduce((sum, t) => sum + t.hours, 0).toFixed(1)}</strong>
                </Table.Summary.Cell>
                <Table.Summary.Cell index={2}>
                  <strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(totalClaim)}</strong>
                </Table.Summary.Cell>
              </Table.Summary.Row>
            </Table.Summary>
          )}
        />
      </div>
    );
  }

  // Multiple periods - show per-period breakdown
  return (
    <div>
      {periodSummaries.map((summary, idx) => (
        <div key={summary.periodId} style={{ marginBottom: 32, paddingBottom: 24, borderBottom: idx < periodSummaries.length - 1 ? '1px solid rgba(154, 123, 47, 0.2)' : 'none' }}>
          {/* Period header */}
          <Title level={5} style={{ color: 'var(--c-text-2)', marginBottom: 16 }}>
            תקופה {idx + 1}: {summary.firstMonth} — {summary.lastMonth}
            <span style={{ marginRight: 16, color: 'var(--c-text)', fontWeight: 'normal', fontSize: '0.9em' }}>
              | שכר שעתי: {formatCurrency(summary.hourlyWage)}
              {summary.minimumApplied && (
                <span style={{ color: 'var(--c-danger)' }}> (מינימום, קלט {formatCurrency(summary.salaryInputAmount)})</span>
              )}
            </span>
          </Title>

          {/* Period stats */}
          <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
            <Col span={6}>
              <Statistic title="משמרות" value={shiftsByPeriod[summary.periodId].length} />
            </Col>
            <Col span={6}>
              <Statistic title="שעות עבודה" value={summary.totalHours.toFixed(1)} />
            </Col>
            <Col span={6}>
              <Statistic title="שעות רגילות" value={summary.regularHours.toFixed(1)} valueStyle={{ color: 'var(--c-text-2)' }} />
            </Col>
            <Col span={6}>
              <Statistic title="שעות נוספות" value={summary.otHours.toFixed(1)} valueStyle={{ color: 'var(--c-warn)' }} />
            </Col>
          </Row>

          {/* Period tier breakdown */}
          <Table
            dataSource={summary.tierSummary}
            columns={[
              {
                title: 'דרגה',
                dataIndex: 'tier',
                key: 'tier',
                render: (tier: string, record: TierSummary) => (
                  <Tag color={record.color} style={{ fontSize: '1em' }}>{tier}</Tag>
                ),
              },
              {
                title: 'שעות',
                dataIndex: 'hours',
                key: 'hours',
                render: (v: number) => <span className="ltr-number">{v.toFixed(1)}</span>,
              },
              {
                title: 'תעריף שעתי',
                key: 'rate',
                render: (_: unknown, record: TierSummary) => {
                  const rateMap: Record<string, number> = {
                    '100%': 1.0, '125%': 1.25, '150%': 1.5, '175%': 1.75, '200%': 2.0,
                  };
                  const rate = (rateMap[record.tier] || 1.0) * summary.hourlyWage;
                  return <span className="ltr-number">{formatCurrency(rate)}</span>;
                },
              },
              {
                title: 'סכום לתביעה',
                dataIndex: 'amount',
                key: 'amount',
                render: (v: number, record: TierSummary) => {
                  if (record.tier === '100%') {
                    return <span className="ltr-number">{formatCurrency(v)} (לא נתבע)</span>;
                  }
                  return <span className="ltr-number" style={{ fontWeight: 'bold' }}>{formatCurrency(v)}</span>;
                },
              },
            ]}
            rowKey="tier"
            pagination={false}
            size="small"
            summary={() => (
              <Table.Summary fixed>
                <Table.Summary.Row style={{ background: 'rgba(154, 123, 47, 0.1)' }}>
                  <Table.Summary.Cell index={0}><strong>סה״כ תקופה</strong></Table.Summary.Cell>
                  <Table.Summary.Cell index={1}>
                    <strong className="ltr-number">{summary.tierSummary.reduce((sum, t) => sum + t.hours, 0).toFixed(1)}</strong>
                  </Table.Summary.Cell>
                  <Table.Summary.Cell index={2}></Table.Summary.Cell>
                  <Table.Summary.Cell index={3}>
                    <strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(summary.totalClaim)}</strong>
                  </Table.Summary.Cell>
                </Table.Summary.Row>
              </Table.Summary>
            )}
          />
        </div>
      ))}

      {/* Grand total */}
      <div style={{ padding: '16px', background: 'rgba(154, 123, 47, 0.1)', borderRadius: 8, textAlign: 'center' }}>
        <Title level={4} style={{ color: 'var(--c-accent)', margin: 0 }}>
          סה״כ כל התקופות: {formatCurrency(totalClaim)}
        </Title>
      </div>
    </div>
  );
};
