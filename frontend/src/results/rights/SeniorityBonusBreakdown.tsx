import { Card, Collapse, Statistic, Row, Col } from 'antd';
import { RiseOutlined } from '@ant-design/icons';
import { ResultTable as Table } from '../ResultTable';
import type { SeniorityBonusMonthDetail, SeniorityBonusResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';

// ====== Seniority bonus (תוספת ותק) by the industry order ======

interface SeniorityBonusBreakdownProps {
  seniorityBonus: SeniorityBonusResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

const BASE_TITLE: Record<string, string> = { hour: 'שעות עבודה', month_fixed: 'היקף משרה', percent: 'שכר × היקף משרה' };
const RATE_TITLE: Record<string, string> = { hour: 'לשעה', month_fixed: 'לשנת ותק', percent: 'לשנת ותק' };

export const SeniorityBonusBreakdown: React.FC<SeniorityBonusBreakdownProps> = ({ seniorityBonus, limitation, generalWindow }) => {
  const windowStart = generalWindow?.effective_window_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);
  const unit = seniorityBonus.unit;

  const columns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, r: SeniorityBonusMonthDetail) => <ClaimStatusIcon status={monthStatus(r.month)} />,
    },
    { title: 'חודש', key: 'month', render: (_: unknown, r: SeniorityBonusMonthDetail) => formatMonth(r.month) },
    { title: 'שנות ותק', key: 'years', render: (_: unknown, r: SeniorityBonusMonthDetail) => r.completed_years },
    {
      title: BASE_TITLE[unit] ?? 'בסיס',
      key: 'base',
      render: (_: unknown, r: SeniorityBonusMonthDetail) => (
        <span className="ltr-number">{unit === 'percent' ? formatCurrency(r.base) : formatNumber(r.base, 2)}</span>
      ),
    },
    {
      title: `תעריף ${RATE_TITLE[unit] ?? ''}`,
      key: 'rate',
      render: (_: unknown, r: SeniorityBonusMonthDetail) => (
        <span className="ltr-number">{unit === 'percent' ? `${formatNumber(r.rate * 100, 2)}%` : formatCurrency(r.rate)}</span>
      ),
    },
    {
      title: 'סכום',
      key: 'amount',
      render: (_: unknown, r: SeniorityBonusMonthDetail) => (
        <ClaimAmount amount={r.claim_amount} status={monthStatus(r.month)} partial={findPartialMonth(limitation?.partial_months, r.month)} />
      ),
    },
  ];

  const expired = seniorityBonus.monthly_breakdown.filter(m => monthStatus(m.month) === 'excluded');
  const active = seniorityBonus.monthly_breakdown.filter(m => monthStatus(m.month) !== 'excluded');
  const table = (rows: SeniorityBonusMonthDetail[]) => (
    <Table
      dataSource={rows.map((m, i) => ({ ...m, key: i }))}
      columns={columns}
      pagination={false}
      size="small"
      style={{ marginTop: 8 }}
      rowClassName={(r) => monthStatus(r.month) === 'excluded' ? 'row-excluded' : ''}
    />
  );

  return (
    <Card
      title={<span><RiseOutlined style={{ marginLeft: 8 }} />תוספת ותק<LegalSourceTip topic="seniority_bonus" /></span>}
      size="small"
      style={{ borderRadius: 8, boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)', background: 'var(--c-surface-2)' }}
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={12}>
          <Statistic title="שווי לפני התיישנות" value={seniorityBonus.grand_total} formatter={moneyFormatter} suffix="₪" />
        </Col>
        <Col span={12}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? seniorityBonus.grand_total}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>
      <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginBottom: 8 }}>
        לפי צו ההרחבה בענף, בסכומים שנקבעו בצו וללא הצמדה.
      </div>
      <Collapse
        size="small"
        items={[{
          key: 'monthly',
          label: <span style={{ fontWeight: 500 }}>פירוט חודשי</span>,
          children: (
            <>
              {expired.length > 0 && (
                <ExpiredDrawer range={monthsRange(expired.map(m => m.month))} amount={expired.reduce((s, m) => s + m.claim_amount, 0)}>
                  {table(expired)}
                </ExpiredDrawer>
              )}
              {table(active)}
            </>
          ),
        }]}
      />
    </Card>
  );
};
