import { Card, Collapse, Space } from 'antd';
import { ResultTable as Table } from './ResultTable';
import {
  PercentageOutlined,
} from '@ant-design/icons';
import type { MonthAggregate } from './types';
import { formatMonth } from './format';
import { monthClaimStatus } from './limitationStatus';
import { ExpiredDrawer } from './limitation/ExpiredDrawer';
import { monthsRange } from './limitation/expiredRange';
import { LegalSourceTip } from '../legal/LegalSourceTip';
import { BackgroundLink } from '../legal/background/BackgroundLink';

// ============================================================================
// ג2. JobScopeDisplay - היקף משרה — פירוט חודשי
// ============================================================================

export const JobScopeDisplay: React.FC<{ monthAggregates?: MonthAggregate[]; windowStart?: string; average?: number | null }> = ({
  monthAggregates = [],
  windowStart,
  average,
}) => {
  if (!monthAggregates.length) {
    return null;
  }

  // The average comes from SSOT layer 8 (presentation.facts.job_scope_average)
  const avgPercent = ((average ?? 0) * 100).toFixed(1);

  // Sort by month (ascending chronological order)
  const sorted = [...monthAggregates].sort((a, b) => {
    if (a.month[0] !== b.month[0]) return a.month[0] - b.month[0];
    return a.month[1] - b.month[1];
  });

  // Time-barred months go into the closed grey drawer
  const expired = sorted.filter(m => monthClaimStatus(m.month, windowStart) === 'excluded');
  const active = sorted.filter(m => monthClaimStatus(m.month, windowStart) !== 'excluded');

  const columns = [
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חודש</span>,
      key: 'month',
      render: (_: unknown, record: MonthAggregate) => (
        <span style={{ color: 'var(--c-text)' }}>{formatMonth(record.month)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חישוב</span>,
      key: 'calc',
      render: (_: unknown, r: MonthAggregate) => {
        const weekly = r.pattern_weekly_hours.toFixed(1);
        const full = r.full_time_weekly_hours;
        const partial = r.employed_days < r.days_in_month;
        return (
          <span style={{ color: 'var(--c-text)' }}>
            {weekly} שעות שבועיות לפי הדפוס ÷ {full}
            {partial && ` × ${r.employed_days}/${r.days_in_month} ימים בחודש`}
          </span>
        );
      },
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>היקף אפקטיבי</span>,
      dataIndex: 'job_scope',
      key: 'job_scope',
      render: (v: number) => {
        const percent = (v * 100).toFixed(1);
        // Partial scope is not a loss: plain text colour (red is for loss only)
        return (
          <span className="ltr-number" style={{ color: 'var(--c-text)', fontWeight: 'bold' }}>
            {percent}%
          </span>
        );
      },
    },
  ];

  const monthTable = (rows: MonthAggregate[]) => (
    <Table
      dataSource={rows}
      columns={columns}
      rowKey={(record) => `${record.month[0]}-${record.month[1]}`}
      pagination={false}
      size="small"
    />
  );

  const collapseItems = [
    {
      key: 'job-scope',
      label: (
        <Space>
          <PercentageOutlined />
          <span>היקף משרה — ממוצע: {avgPercent}% ({monthAggregates.length} חודשים)</span>
        </Space>
      ),
      children: (
        <>
          {expired.length > 0 && (
            <ExpiredDrawer range={monthsRange(expired.map(m => m.month))}>{monthTable(expired)}</ExpiredDrawer>
          )}
          {monthTable(active)}
        </>
      ),
    },
  ];

  return (
    <Card
      extra={<BackgroundLink topic="job_scope" />}
      title={
        <Space>
          <PercentageOutlined />
          <span>היקף משרה — פירוט חודשי</span>
          <LegalSourceTip topic="job_scope" />
        </Space>
      }
      className="results-card"
    >
      <div style={{ marginBottom: 12, color: 'var(--c-text-2)' }}>
        היקף המשרה הוא השעות השבועיות לפי דפוס העבודה חלקי 42, עד 100%. בחודש חלקי הוא מחושב לפי חלק הימים שבהם העובד הועסק.
      </div>
      <Collapse items={collapseItems} defaultActiveKey={[]} />
    </Card>
  );
};
