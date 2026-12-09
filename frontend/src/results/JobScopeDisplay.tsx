import {
  Card,
  Table,
  Collapse,
  Space,
} from 'antd';
import {
  PercentageOutlined,
} from '@ant-design/icons';
import type { MonthAggregate } from './types';
import { formatMonth } from './format';

// ============================================================================
// ג2. JobScopeDisplay - היקף משרה — פירוט חודשי
// ============================================================================

export const JobScopeDisplay: React.FC<{ monthAggregates?: MonthAggregate[] }> = ({
  monthAggregates = [],
}) => {
  if (!monthAggregates.length) {
    return null;
  }

  // Calculate average job_scope
  const avgJobScope = monthAggregates.reduce((sum, m) => sum + m.job_scope, 0) / monthAggregates.length;
  const avgPercent = (avgJobScope * 100).toFixed(1);

  // Sort by month (ascending chronological order)
  const sorted = [...monthAggregates].sort((a, b) => {
    if (a.month[0] !== b.month[0]) return a.month[0] - b.month[0];
    return a.month[1] - b.month[1];
  });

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
        // Red if under 100%, regular color if 100%
        const color = v < 1.0 ? 'var(--c-danger)' : 'var(--c-text)';
        return (
          <span className="ltr-number" style={{ color, fontWeight: 'bold' }}>
            {percent}%
          </span>
        );
      },
    },
  ];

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
        <Table
          dataSource={sorted}
          columns={columns}
          rowKey={(record) => `${record.month[0]}-${record.month[1]}`}
          pagination={false}
          size="small"
          rowClassName={(record) => {
            if (record.job_scope < 1.0) return 'under-scope-row';
            return '';
          }}
        />
      ),
    },
  ];

  return (
    <Card
      title={
        <Space>
          <PercentageOutlined />
          <span>היקף משרה — פירוט חודשי</span>
        </Space>
      }
      className="results-card"
    >
      <div style={{ marginBottom: 12, color: 'var(--c-text-2)' }}>
        היקף המשרה נקבע לפי דפוס העבודה: שעות העבודה השבועיות ÷ 42 שעות שבועיות למשרה מלאה, עד 100%.
        הוא לא מחושב לפי שעות החודש ÷ 182, ולכן חודש עם פחות ימי עבודה לא מקטין את ההיקף.
        בחודש שבו העובד הועסק רק בחלקו, ההיקף מוכפל בחלק הימים שבהם הועסק.
      </div>
      <Collapse items={collapseItems} defaultActiveKey={[]} />
    </Card>
  );
};
