import { useRightScreen } from '../presentationContext';
import { Card, Collapse, Space, Statistic, Row, Col } from 'antd';
import { RiseOutlined } from '@ant-design/icons';
import { ResultTable as Table } from '../ResultTable';
import type { SeniorityBonusMonthDetail, SeniorityBonusResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, RightClaimTag } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ====== Seniority bonus (תוספת ותק) by the industry order ======

interface SeniorityBonusBreakdownProps {
  seniorityBonus: SeniorityBonusResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

const BASE_TITLE: Record<string, string> = {
  hour: 'שעות עבודה', month_fixed: 'היקף משרה', percent: 'שכר × היקף משרה', tariff_gap: 'שכר תעריף × היקף משרה',
};
const RATE_TITLE: Record<string, string> = { hour: 'לשעה', month_fixed: 'לשנת ותק', percent: 'לשנת ותק', tariff_gap: 'לשנת ותק' };
const NOTE: Record<string, string> = {
  hour: 'לפי צו ההרחבה בענף, בסכומים שנקבעו בצו וללא הצמדה.',
  month_fixed: 'לפי צו ההרחבה בענף, בסכומים שנקבעו בצו וללא הצמדה, לפי היקף המשרה.',
  percent: 'לפי צו ההרחבה בענף, מהשכר ששולם בפועל.',
  tariff_gap: 'לפי צו ההרחבה בענף, משכר התעריף של דרגה 1. נתבע רק החלק שהשכר ששולם מעל שכר המינימום לא כיסה.',
};
const MONEY_BASE = new Set(['percent', 'tariff_gap']);

export const SeniorityBonusBreakdown: React.FC<SeniorityBonusBreakdownProps> = ({ seniorityBonus, limitation, generalWindow }) => {
  const screen = useRightScreen('seniority_bonus');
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
        <span className="ltr-number">{MONEY_BASE.has(unit) ? formatCurrency(r.base) : formatNumber(r.base, 2)}</span>
      ),
    },
    {
      title: `תעריף ${RATE_TITLE[unit] ?? ''}`,
      key: 'rate',
      render: (_: unknown, r: SeniorityBonusMonthDetail) => (
        <span className="ltr-number">{MONEY_BASE.has(unit) ? `${formatNumber(r.rate * 100, 2)}%` : formatCurrency(r.rate)}</span>
      ),
    },
    ...(unit === 'tariff_gap' ? [{
      title: 'שכר מעל המינימום',
      key: 'offset',
      render: (_: unknown, r: SeniorityBonusMonthDetail) => <span className="ltr-number">{formatCurrency(r.offset ?? 0)}</span>,
    }] : []),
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
      extra={<BackgroundLink topic="seniority_bonus" />}
      title={<Space><span><RiseOutlined style={{ marginLeft: 8 }} />תוספת ותק</span><LegalSourceTip topic="seniority_bonus" /><RightClaimTag right="seniority_bonus" /></Space>}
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
        {NOTE[unit] ?? NOTE.hour}
      </div>
      <Collapse
        size="small"
        items={[{
          key: 'monthly',
          label: <span style={{ fontWeight: 500 }}>פירוט חודשי</span>,
          children: (
            <>
              {expired.length > 0 && (
                <ExpiredDrawer range={monthsRange(expired.map(m => m.month))} amount={screen.expired_total}>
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
