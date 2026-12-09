import { useState } from 'react';
import {
  Card,
  Table,
  Statistic,
  Tag,
  Row,
  Col,
  Tooltip,
  Space,
  Alert,
} from 'antd';
import {
  ClockCircleOutlined,
  BankOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import type { TrainingFundMonthDetail, TrainingFundResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth } from '../format';

// ============================================================================
// ז2. TrainingFundBreakdown - פירוט קרן השתלמות
// ============================================================================

const TRAINING_FUND_INDUSTRY_LABELS: Record<string, string> = {
  general: 'כללי',
  construction: 'בנייה',
  cleaning: 'ניקיון',
  agriculture: 'חקלאות',
};

interface TrainingFundBreakdownProps {
  trainingFund: TrainingFundResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
  filingDate?: string;
}

export const TrainingFundBreakdown: React.FC<TrainingFundBreakdownProps> = ({ trainingFund, limitation, generalWindow, filingDate: _filingDate }) => {
  const [expandedYears, setExpandedYears] = useState<number[]>([]);

  if (!trainingFund.eligible) {
    return (
      <Card
        title={
          <span>
            <BankOutlined style={{ marginLeft: 8 }} />
            קרן השתלמות
          </span>
        }
        size="small"
        style={{
          borderRadius: 8,
          boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
          background: 'var(--c-surface-2)',
        }}
      >
        <Alert
          type="warning"
          showIcon
          message={trainingFund.ineligible_reason || 'לא זכאי לקרן השתלמות'}
        />
      </Card>
    );
  }

  // Group months by year for collapsible display
  const monthsByYear: Record<number, TrainingFundMonthDetail[]> = {};
  for (const m of trainingFund.monthly_detail) {
    const year = m.month[0];
    if (!monthsByYear[year]) monthsByYear[year] = [];
    monthsByYear[year].push(m);
  }
  const years = Object.keys(monthsByYear).map(Number).sort((a, b) => a - b);

  // Helper: check if a month is within the limitation window
  const isMonthClaimable = (month: [number, number]): boolean => {
    if (!generalWindow?.effective_window_start) return true;
    const windowStart = new Date(generalWindow.effective_window_start);
    const monthDate = new Date(month[0], month[1] - 1, 1);
    return monthDate >= windowStart;
  };

  // Helper: check if entire year is excluded
  const isYearFullyExcluded = (year: number): boolean => {
    if (!generalWindow?.effective_window_start) return false;
    const yearMonths = monthsByYear[year] || [];
    return yearMonths.length > 0 && yearMonths.every(m => !isMonthClaimable(m.month));
  };

  // Helper to get effective rate from segments (weighted average)
  const getEffectiveRate = (m: TrainingFundMonthDetail): number => {
    if (!m.segments || m.segments.length === 0) return 0;
    if (m.segments.length === 1) return m.segments[0].employer_rate;
    // Weighted average by days
    const totalDays = m.segments.reduce((sum, s) => sum + s.days, 0);
    if (totalDays === 0) return 0;
    return m.segments.reduce((sum, s) => sum + s.employer_rate * s.days, 0) / totalDays;
  };

  // Calculate yearly summaries
  const yearSummaries = years.map(year => {
    const yearMonths = monthsByYear[year];
    const totalValue = yearMonths.reduce((sum, m) => sum + m.month_required, 0);
    const avgSalary = yearMonths.reduce((sum, m) => sum + m.salary_base, 0) / yearMonths.length;
    const avgRate = yearMonths.reduce((sum, m) => sum + getEffectiveRate(m), 0) / yearMonths.length;
    const eligibleCount = yearMonths.filter(m => m.eligible_this_month).length;
    const splitMonthCount = yearMonths.filter(m => m.is_split_month).length;
    return {
      year,
      monthsCount: yearMonths.length,
      eligibleCount,
      totalValue,
      avgSalary,
      avgRate,
      splitMonthCount,
    };
  });

  // Month columns for expanded view
  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        isMonthClaimable(record.month)
          ? <Tooltip title="בתוך חלון ההתיישנות"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>
          : <Tooltip title="התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>
      ),
    },
    {
      title: 'חודש',
      key: 'month',
      width: 100,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        <Space>
          {formatMonth(record.month)}
          {record.is_split_month && <Tag color="orange" style={{ fontSize: 10 }}>חצוי</Tag>}
        </Space>
      ),
    },
    {
      title: 'שכר בסיס',
      key: 'salary',
      width: 110,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        <span className="ltr-number">{formatCurrency(record.salary_base)}</span>
      ),
    },
    {
      title: 'משקל',
      key: 'hours_weight',
      width: 70,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        <span>{(record.hours_weight * 100).toFixed(0)}%</span>
      ),
    },
    {
      title: 'שיעור',
      key: 'rate',
      width: 100,
      render: (_: unknown, record: TrainingFundMonthDetail) => {
        if (record.is_split_month && record.segments.length > 1) {
          // Show both rates for split months
          return (
            <Space direction="vertical" size={0} style={{ fontSize: 11 }}>
              {record.segments.map((seg, i) => (
                <span key={i}>
                  {seg.days}י׳: {(seg.employer_rate * 100).toFixed(1)}%
                </span>
              ))}
            </Space>
          );
        }
        const rate = record.segments[0]?.employer_rate ?? 0;
        return <span>{(rate * 100).toFixed(1)}%</span>;
      },
    },
    {
      title: 'ותק',
      key: 'seniority',
      width: 60,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        record.seniority_years !== null
          ? <span>{record.seniority_years.toFixed(1)}</span>
          : <span>—</span>
      ),
    },
    {
      title: 'זכאי',
      key: 'eligible',
      width: 60,
      render: (_: unknown, record: TrainingFundMonthDetail) => (
        record.eligible_this_month
          ? <Tag color="green">כן</Tag>
          : <Tag color="red">לא</Tag>
      ),
    },
    {
      title: 'נדרש',
      key: 'required',
      width: 100,
      render: (_: unknown, record: TrainingFundMonthDetail) => {
        const excluded = !isMonthClaimable(record.month);
        return (
          <span
            className="ltr-number"
            style={{
              color: excluded ? 'var(--c-text-2)' : 'var(--c-accent)',
              textDecoration: excluded ? 'line-through' : 'none',
            }}
          >
            {formatCurrency(record.month_required)}
          </span>
        );
      },
    },
  ];

  // Year columns for summary table
  const yearColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        isYearFullyExcluded(record.year)
          ? <Tooltip title="מחוץ לחלון ההתיישנות — התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>
          : <Tooltip title="בתוך חלון ההתיישנות — ניתן לתבוע"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>
      ),
    },
    { title: 'שנה', dataIndex: 'year', key: 'year', width: 70 },
    { title: 'חודשים', dataIndex: 'monthsCount', key: 'months', width: 70 },
    { title: 'זכאים', dataIndex: 'eligibleCount', key: 'eligible', width: 70 },
    {
      title: 'שיעור ממוצע',
      key: 'avgRate',
      width: 90,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span>{(record.avgRate * 100).toFixed(1)}%</span>
      ),
    },
    {
      title: 'שכר ממוצע',
      key: 'avgSalary',
      width: 110,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span className="ltr-number">{formatCurrency(record.avgSalary)}</span>
      ),
    },
    {
      title: 'שווי',
      key: 'totalValue',
      width: 110,
      render: (_: unknown, record: typeof yearSummaries[0]) => {
        const excluded = isYearFullyExcluded(record.year);
        return (
          <span
            className="ltr-number"
            style={{
              color: excluded ? 'var(--c-text-2)' : 'var(--c-accent)',
              textDecoration: excluded ? 'line-through' : 'none',
            }}
          >
            {formatCurrency(record.totalValue)}
          </span>
        );
      },
    },
  ];

  // Expandable row to show monthly breakdown
  const expandedRowRender = (record: typeof yearSummaries[0]) => {
    const yearMonths = monthsByYear[record.year];
    return (
      <Table
        dataSource={yearMonths.map((m, i) => ({ ...m, key: i }))}
        columns={monthColumns}
        pagination={false}
        size="small"
        style={{ margin: 0 }}
        rowClassName={(record) => !isMonthClaimable(record.month) ? 'row-excluded' : (!record.eligible_this_month ? 'row-disabled' : '')}
      />
    );
  };

  // Build title with tags
  const titleTags = [];
  if (trainingFund.is_construction_foreman) {
    titleTags.push(<Tag key="foreman" color="purple">מנהל עבודה</Tag>);
  }
  if (trainingFund.used_custom_tiers) {
    titleTags.push(<Tag key="custom" color="orange">חוזה אישי</Tag>);
  }
  if (trainingFund.recreation_pending) {
    titleTags.push(<Tag key="pending" color="gold">ממתין להבראה</Tag>);
  }

  return (
    <Card
      title={
        <Space>
          <span>
            <BankOutlined style={{ marginLeft: 8 }} />
            קרן השתלמות — {TRAINING_FUND_INDUSTRY_LABELS[trainingFund.industry] || trainingFund.industry}
          </span>
          {titleTags}
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      {trainingFund.recreation_pending && (
        <Alert
          type="info"
          showIcon
          message="הסכום יעודכן לאחר חישוב הבראה"
          style={{ marginBottom: 16 }}
        />
      )}

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Statistic
            title="סה״כ חודשים"
            value={trainingFund.monthly_detail.length}
          />
        </Col>
        <Col span={6}>
          <Statistic
            title="סה״כ נדרש"
            value={trainingFund.required_total}
            precision={2}
            suffix="₪"
          />
        </Col>
        <Col span={6}>
          <Statistic
            title="הפרשות בפועל"
            value={trainingFund.actual_deposits}
            precision={2}
            suffix="₪"
          />
        </Col>
        <Col span={6}>
          <Statistic
            title="אחרי התיישנות"
            value={limitation?.claimable_amount ?? trainingFund.claim_before_deductions}
            precision={2}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>

      <Table
        dataSource={yearSummaries.map(s => ({ ...s, key: s.year }))}
        columns={yearColumns}
        pagination={false}
        size="small"
        expandable={{
          expandedRowRender,
          rowExpandable: () => true,
          expandedRowKeys: expandedYears,
          onExpand: (expanded, record) => {
            setExpandedYears(expanded
              ? [...expandedYears, record.year]
              : expandedYears.filter(y => y !== record.year)
            );
          },
        }}
        rowClassName={(record) => isYearFullyExcluded(record.year) ? 'row-excluded' : ''}
      />
    </Card>
  );
};
