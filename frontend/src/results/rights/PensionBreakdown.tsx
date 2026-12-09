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
  CheckCircleOutlined,
  SafetyOutlined,
} from '@ant-design/icons';
import type { PensionMonthData, PensionResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth } from '../format';

// ============================================================================
// ז. PensionBreakdown - פירוט פנסיה
// ============================================================================


interface PensionBreakdownProps {
  pension: PensionResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
  filingDate?: string;
}

export const PensionBreakdown: React.FC<PensionBreakdownProps> = ({ pension, limitation, generalWindow, filingDate: _filingDate }) => {
  const [expandedYears, setExpandedYears] = useState<number[]>([]);

  const industryLabels: Record<string, string> = {
    general: 'כללי',
    construction: 'בנייה',
    agriculture: 'חקלאות',
    cleaning: 'ניקיון',
  };

  if (!pension.entitled) {
    return (
      <Card
        title={
          <span>
            <SafetyOutlined style={{ marginLeft: 8 }} />
            פנסיה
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
          message="לא זכאי לפנסיה (הופעל ביטול)"
        />
      </Card>
    );
  }

  // Group months by year for collapsible display
  const monthsByYear: Record<number, PensionMonthData[]> = {};
  for (const m of pension.months) {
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

  // Helper: check if entire year is excluded (all months before limitation window)
  const isYearFullyExcluded = (year: number): boolean => {
    if (!generalWindow?.effective_window_start) return false;
    const yearMonths = monthsByYear[year] || [];
    return yearMonths.length > 0 && yearMonths.every(m => !isMonthClaimable(m.month));
  };

  // Calculate yearly summaries
  const yearSummaries = years.map(year => {
    const yearMonths = monthsByYear[year];
    const totalValue = yearMonths.reduce((sum, m) => sum + m.month_value, 0);
    const avgSalary = yearMonths.reduce((sum, m) => sum + m.salary_monthly, 0) / yearMonths.length;
    const avgRate = yearMonths.reduce((sum, m) => sum + m.pension_rate, 0) / yearMonths.length;
    return {
      year,
      monthsCount: yearMonths.length,
      totalValue,
      avgSalary,
      avgRate,
    };
  });

  // Month columns for expanded view
  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: PensionMonthData) => (
        isMonthClaimable(record.month)
          ? <Tooltip title="בתוך חלון ההתיישנות"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>
          : <Tooltip title="התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>
      ),
    },
    {
      title: 'חודש',
      key: 'month',
      width: 120,
      render: (_: unknown, record: PensionMonthData) => formatMonth(record.month),
    },
    {
      title: 'שכר חודשי',
      key: 'salary',
      width: 120,
      render: (_: unknown, record: PensionMonthData) => (
        <span className="ltr-number">{formatCurrency(record.salary_monthly)}</span>
      ),
    },
    {
      title: 'היקף משרה',
      key: 'scope',
      width: 80,
      render: (_: unknown, record: PensionMonthData) => (
        <span>{(record.job_scope * 100).toFixed(0)}%</span>
      ),
    },
    {
      title: 'שיעור',
      key: 'rate',
      width: 80,
      render: (_: unknown, record: PensionMonthData) => (
        <span>{(record.pension_rate * 100).toFixed(1)}%</span>
      ),
    },
    {
      title: 'שווי',
      key: 'value',
      width: 100,
      render: (_: unknown, record: PensionMonthData) => {
        const excluded = !isMonthClaimable(record.month);
        return (
          <span
            className="ltr-number"
            style={{
              color: excluded ? 'var(--c-text-2)' : 'var(--c-accent)',
              textDecoration: excluded ? 'line-through' : 'none',
            }}
          >
            {formatCurrency(record.month_value)}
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
    { title: 'שנה', dataIndex: 'year', key: 'year', width: 80 },
    { title: 'חודשים', dataIndex: 'monthsCount', key: 'months', width: 80 },
    {
      title: 'שיעור ממוצע',
      key: 'avgRate',
      width: 100,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span>{(record.avgRate * 100).toFixed(1)}%</span>
      ),
    },
    {
      title: 'שכר ממוצע',
      key: 'avgSalary',
      width: 120,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span className="ltr-number">{formatCurrency(record.avgSalary)}</span>
      ),
    },
    {
      title: 'שווי',
      key: 'totalValue',
      width: 120,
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
        rowClassName={(record) => !isMonthClaimable(record.month) ? 'row-excluded' : ''}
      />
    );
  };

  // Get unique pension rates from claimable months only
  const claimableMonths = pension.months.filter(m => isMonthClaimable(m.month));
  const uniqueRates = [...new Set(claimableMonths.map(m => m.pension_rate))].sort((a, b) => a - b);
  const ratesLabel = uniqueRates.length > 0
    ? uniqueRates.map(r => `${(r * 100).toFixed(1)}%`).join(' / ')
    : '';

  return (
    <Card
      title={
        <Space>
          <span>
            <SafetyOutlined style={{ marginLeft: 8 }} />
            פנסיה — {industryLabels[pension.industry] || pension.industry}
          </span>
          {ratesLabel && <Tag color="blue">{ratesLabel}</Tag>}
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic
            title="סה״כ חודשים"
            value={pension.months.length}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי לפני התיישנות"
            value={pension.grand_total_value}
            precision={2}
            suffix="₪"
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? pension.grand_total_value}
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
