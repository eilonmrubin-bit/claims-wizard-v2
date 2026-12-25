import { useRightScreen } from '../presentationContext';
import { Card, Collapse, Space, Statistic, Row, Col } from 'antd';
import { GiftOutlined } from '@ant-design/icons';
import { ResultTable as Table } from '../ResultTable';
import type { IndustryAllowanceMonthDetail, IndustryAllowanceResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, RightClaimTag } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';
import type { LegalTopicId } from '../../legal/sources';
import { ALLOWANCE_TITLES } from '../allowanceTitles';

// ====== Annual grant / meal money / family allowance / shift supplement by the industry order ======

const BASIS: Record<string, string> = { work_days: 'ימי עבודה', monthly_wage: 'שכר × היקף משרה', job_scope: 'היקף משרה',
  second_shift: 'משמרת שנייה', night_shift: 'משמרת לילה' };
const SPOUSE: Record<string, string> = { not_working: 'בן/בת הזוג לא עובד/ת', working: 'בן/בת הזוג עובד/ת' };

interface Props {
  allowance: IndustryAllowanceResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

export const IndustryAllowanceBreakdown: React.FC<Props> = ({ allowance, limitation, generalWindow }) => {
  const screen = useRightScreen(allowance.right_id);
  const windowStart = generalWindow?.claim_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);
  const title = ALLOWANCE_TITLES[allowance.right_id] ?? allowance.right_id;

  const byShifts = allowance.right_id === 'shift_supplement';

  const columns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, r: IndustryAllowanceMonthDetail) => <ClaimStatusIcon status={monthStatus(r.month)} />,
    },
    { title: 'חודש', key: 'month', render: (_: unknown, r: IndustryAllowanceMonthDetail) => formatMonth(r.month) },
    { title: byShifts ? 'משמרת' : 'בסיס', key: 'basis', render: (_: unknown, r: IndustryAllowanceMonthDetail) => BASIS[r.basis] ?? r.basis },
    ...(byShifts ? [
      { title: 'מספר משמרות', key: 'shifts', render: (_: unknown, r: IndustryAllowanceMonthDetail) => <span className="ltr-number">{formatNumber(r.shifts ?? 0, 0)}</span> },
      { title: 'שעות עבודה', key: 'shift_hours', render: (_: unknown, r: IndustryAllowanceMonthDetail) => <span className="ltr-number">{formatNumber(r.shift_hours ?? 0, 2)}</span> },
    ] : []),
    {
      title: byShifts ? 'שעות תוספת' : 'כמות',
      key: 'base',
      render: (_: unknown, r: IndustryAllowanceMonthDetail) => (
        <span className="ltr-number">{r.basis === 'monthly_wage' ? formatCurrency(r.base) : formatNumber(r.base, 2)}</span>
      ),
    },
    {
      title: byShifts ? 'שכר לשעה' : 'תעריף',
      key: 'rate',
      render: (_: unknown, r: IndustryAllowanceMonthDetail) => (
        <span className="ltr-number">{r.basis === 'monthly_wage' ? `1/${formatNumber(1 / r.rate, 0)}` : formatCurrency(r.rate)}</span>
      ),
    },
    {
      title: 'סכום',
      key: 'amount',
      render: (_: unknown, r: IndustryAllowanceMonthDetail) => (
        <ClaimAmount amount={r.claim_amount} status={monthStatus(r.month)} partial={findPartialMonth(limitation?.partial_months, r.month)} />
      ),
    },
  ];

  const expired = allowance.monthly_breakdown.filter(m => monthStatus(m.month) === 'excluded');
  const active = allowance.monthly_breakdown.filter(m => monthStatus(m.month) !== 'excluded');
  const table = (rows: IndustryAllowanceMonthDetail[]) => (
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
      extra={<BackgroundLink topic={allowance.right_id as LegalTopicId} />}
      title={<Space><span><GiftOutlined style={{ marginLeft: 8 }} />{title}</span><LegalSourceTip topic={allowance.right_id as LegalTopicId} /><RightClaimTag right={allowance.right_id} /></Space>}
      size="small"
      style={{ borderRadius: 8, boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)', background: 'var(--c-surface-2)' }}
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={12}>
          <Statistic title="שווי לפני התיישנות" value={allowance.grand_total} formatter={moneyFormatter} suffix="₪" />
        </Col>
        <Col span={12}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? allowance.grand_total}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>
      <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginBottom: 8 }}>
        {byShifts
          ? 'שעות התוספת הן 22.5% משעות המשמרת השנייה או 42.5% משעות משמרת הלילה, ושעה נוספת נספרת לפי 125% או 150%. גמול השעות הנוספות נתבע בנפרד, לפי השכר בלי התוספת.'
          : 'לפי צו ההרחבה בענף, בסכומים שנקבעו בצו וללא הצמדה.'}
        {allowance.spouse_status && SPOUSE[allowance.spouse_status] ? ` ${SPOUSE[allowance.spouse_status]}.` : ''}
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
