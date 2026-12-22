import { Tag } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import { formatCurrency, formatHours } from '../format';
import { claimText, type TierSummary } from './helpers';

type TierLimitationRow = TierSummary;

const hours = (v: number) => <span className="ltr-number">{formatHours(v)}</span>;
const amount = (v: number, record: TierLimitationRow, strong: boolean) =>
  record.tier === '100%'
    ? <span className="ltr-number" style={{ color: 'var(--c-text-2)' }}>לא נתבע</span>
    : <span className="ltr-number" style={{ fontWeight: strong ? 'bold' : undefined }}>{formatCurrency(v)}</span>;

/** Tier table with hours and amounts before and after limitation, side by side. */
export const TierLimitationTable: React.FC<{
  /** Tier rows of SSOT layer 8, with their hours and amounts in the claim period */
  rows: TierSummary[];
  /** Hours of every shift (layer 8) */
  totalHours: number;
  /** Overtime total before limitation (SSOT) */
  totalClaim: number;
  /** Overtime total after limitation (SSOT) */
  afterLimitation: number;
  /** Hours in the claim period (layer 8) */
  hoursAfter: number;
}> = ({ rows, totalHours, totalClaim, afterLimitation, hoursAfter }) => {
  const muted = { color: 'var(--c-text-2)' };
  return (
    <Table<TierLimitationRow>
      className="tier-limitation-table"
      dataSource={rows}
      rowKey="key"
      pagination={false}
      size="small"
      columns={[
        {
          title: 'דרגה',
          dataIndex: 'tier',
          key: 'tier',
          render: (tier: string, record: TierLimitationRow) => (
            <Tag color={record.color} style={{ fontSize: '1em' }}>{tier}</Tag>
          ),
        },
        {
          title: 'נתבע לכל שעה',
          key: 'claim',
          render: (_: unknown, record: TierLimitationRow) => claimText(record),
        },
        {
          title: 'לפני התיישנות',
          key: 'before',
          children: [
            { title: 'שעות', dataIndex: 'hours', key: 'hoursBefore', render: (v: number) => <span style={muted}>{hours(v)}</span> },
            { title: 'סכום', dataIndex: 'amount', key: 'amountBefore', render: (v: number, r: TierLimitationRow) => <span style={muted}>{amount(v, r, false)}</span> },
          ],
        },
        {
          title: 'אחרי התיישנות',
          key: 'after',
          children: [
            { title: 'שעות', dataIndex: 'hoursAfter', key: 'hoursAfter', render: (v: number) => hours(v) },
            { title: 'סכום', dataIndex: 'amountAfter', key: 'amountAfter', render: (v: number, r: TierLimitationRow) => amount(v, r, true) },
          ],
        },
      ]}
      summary={() => (
        <Table.Summary>
          <Table.Summary.Row style={{ background: 'rgba(154, 123, 47, 0.1)' }}>
            <Table.Summary.Cell index={0}><strong>סה״כ</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={1}></Table.Summary.Cell>
            <Table.Summary.Cell index={2}><strong className="ltr-number" style={muted}>{formatHours(totalHours)}</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={3}><strong className="ltr-number" style={muted}>{formatCurrency(totalClaim)}</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={4}><strong className="ltr-number">{formatHours(hoursAfter)}</strong></Table.Summary.Cell>
            <Table.Summary.Cell index={5}><strong className="ltr-number" style={{ color: 'var(--c-accent)' }}>{formatCurrency(afterLimitation)}</strong></Table.Summary.Cell>
          </Table.Summary.Row>
        </Table.Summary>
      )}
    />
  );
};
