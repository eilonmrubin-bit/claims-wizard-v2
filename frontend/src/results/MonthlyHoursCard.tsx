import { Card, Collapse, Space } from 'antd';
import { FieldTimeOutlined } from '@ant-design/icons';
import { ResultTable as Table } from './ResultTable';
import type { MonthlyHoursAverage, MonthlyHoursRow } from './types';
import { formatMonth, formatNumber } from './format';
import { weightText } from './monthlyHours';

// ============================================================================
// ממוצע שעות חודשי — the averages the claim states, and how they were computed
// (user, 16.12.2026: a partial month counts in proportion to its employed days)
// ============================================================================

const hours = (v: number) => <span className="ltr-number">{formatNumber(v)}</span>;

export const MonthlyHoursCard: React.FC<{ monthlyHours?: MonthlyHoursAverage }> = ({ monthlyHours }) => {
  if (!monthlyHours || !monthlyHours.months?.length || !(monthlyHours.weight_total > 0)) {
    return null;
  }
  const mh = monthlyHours;
  const partial = mh.months.some(r => r.weight < 0.999999);
  const cut = mh.months.some(r => r.claim_share < 0.999999);

  const columns = [
    { title: 'חודש', key: 'month', render: (_: unknown, r: MonthlyHoursRow) => formatMonth(r.month) },
    {
      title: 'משקל החודש',
      key: 'weight',
      render: (_: unknown, r: MonthlyHoursRow) => (
        <span className="ltr-number">
          {/* a full month says so; only a partial month shows its weight (user, 16.12.2026) */}
          {r.weight < 0.999999
            ? `${weightText(r)} = ${formatNumber(r.weight, 3)}`
            : <span style={{ color: 'var(--c-text-2)' }}>חודש מלא</span>}
        </span>
      ),
    },
    { title: 'שעות רגילות', key: 'regular', render: (_: unknown, r: MonthlyHoursRow) => hours(r.regular_hours) },
    { title: 'שעות נוספות', key: 'ot', render: (_: unknown, r: MonthlyHoursRow) => hours(r.ot_hours) },
    { title: 'סה״כ שעות', key: 'total', render: (_: unknown, r: MonthlyHoursRow) => hours(r.total_hours) },
  ];

  const line = (label: string, calc: string, result: number) => (
    <div style={{ marginBottom: 6 }}>
      <b>{label}:</b> <span className="ltr-number">{calc} = <b>{formatNumber(result)}</b></span>
    </div>
  );

  return (
    <Card
      title={
        <Space>
          <FieldTimeOutlined />
          <span>ממוצע שעות חודשי</span>
        </Space>
      }
      className="results-card"
    >
      <div style={{ marginBottom: 12, color: 'var(--c-text-2)' }}>
        הממוצעים שמופיעים בכתב התביעה, על פני {mh.months.length} חודשים בתקופת התביעה.
        {partial && ' חודש מלא נספר כחודש אחד. חודש שבו העובד הועסק רק בחלק מהימים נספר לפי החלק שבו הועסק: ימי העסקה בחודש ÷ ימים בחודש.'}
        {cut && ' בחודש שרק חלקו בתקופת התביעה, השעות הן של החלק שבתוכה, והמשקל מוכפל באותו חלק.'}
      </div>
      {line('שעות חודשיות', `${formatNumber(mh.total_hours)} שעות ÷ ${formatNumber(mh.weight_total, 3)} חודשים`, mh.avg_total_hours)}
      {line('מתוכן שעות רגילות', `${formatNumber(mh.regular_hours)} שעות ÷ ${formatNumber(mh.weight_total, 3)} חודשים`, mh.avg_regular_hours)}
      {mh.ot_weight_total > 0 &&
        line(
          'שעות נוספות בחודש',
          `${formatNumber(mh.ot_hours)} שעות ÷ ${formatNumber(mh.ot_weight_total, 3)} חודשים שבהם היו שעות נוספות`,
          mh.avg_ot_hours,
        )}
      <Collapse
        style={{ marginTop: 12 }}
        defaultActiveKey={[]}
        items={[{
          key: 'months',
          label: 'פירוט לפי חודש',
          children: (
            <Table
              dataSource={mh.months}
              columns={columns}
              rowKey={r => `${r.month[0]}-${r.month[1]}`}
              pagination={false}
              size="small"
            />
          ),
        }]}
      />
    </Card>
  );
};
