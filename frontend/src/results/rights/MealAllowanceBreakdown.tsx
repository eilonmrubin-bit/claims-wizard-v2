import { useRightScreen } from '../presentationContext';
import { Card, Collapse, Statistic, Row, Col, Space, Alert } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  GiftOutlined,
} from '@ant-design/icons';
import type { MealAllowanceMonthlyBreakdown, MealAllowanceResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter, numberFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, RightClaimTag } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ====== Meal Allowance Breakdown ======

interface MealAllowanceBreakdownProps {
  mealAllowance: MealAllowanceResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

/** Why the nights are not claimed: the circumstance that is missing, and where to change it */
function demandMissing(m: MealAllowanceResult): string {
  const state = (v: boolean | null | undefined, no: string, unknown: string) => (v ? null : v === false ? no : unknown);
  const missing = [
    state(m.no_transport, 'הנתבעת סיפקה הסעה', 'לא צוין אם הנתבעת סיפקה הסעה'),
    state(m.late_finish, 'ברוב ימי העבודה הסיום לא היה אחרי 17:00', 'אין שעות סיום'),
    state(m.far_from_home, 'המרחק מהבית נמוך מ-40 ק״מ', 'לא צוין מרחק מהבית'),
  ].filter(Boolean).join('; ');
  return `אש״ל לא נתבע, כי לא צוין שהנתבעת דרשה ללון ולא מתקיימים כל התנאים: ${missing}. אפשר לתבוע בכל זאת בטופס, בתיבה "לינה ונסיעות".`;
}

export const MealAllowanceBreakdown: React.FC<MealAllowanceBreakdownProps> = ({ mealAllowance, limitation, generalWindow }) => {
  const screen = useRightScreen('meal_allowance');
  const windowStart = generalWindow?.effective_window_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);

  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => <ClaimStatusIcon status={monthStatus(record.month)} />,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חודש</span>,
      key: 'month',
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => (
        <span style={{ color: 'var(--c-text)' }}>{formatMonth(record.month)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>לילות</span>,
      key: 'nights',
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatNumber(record.nights, 0)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>תעריף</span>,
      key: 'rate',
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatCurrency(record.nightly_rate)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>סכום</span>,
      key: 'amount',
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => (
        <ClaimAmount amount={record.claim_amount} status={monthStatus(record.month)} partial={findPartialMonth(limitation?.partial_months, record.month)} />
      ),
    },
  ];

  if (!mealAllowance.entitled) {
    return (
      <Card
        extra={<BackgroundLink topic="meal_allowance" />}
        title={
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            אש״ל (לינה מחוץ לבית)
            <LegalSourceTip topic="meal_allowance" />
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
          message={
            mealAllowance.not_entitled_reason === 'not_construction'
              ? 'אש״ל מגיע רק לעובדי בנייה.'
              : mealAllowance.not_entitled_reason === 'no_lodging_input'
                ? 'לא הוזנו תקופות לינה'
                : mealAllowance.not_entitled_reason === 'demand_not_shown'
                ? demandMissing(mealAllowance)
                : 'הזכות מושבתת'
          }
        />
      </Card>
    );
  }

  // Months wholly outside the limitation window go into a closed, greyed drawer
  const expiredMonths = mealAllowance.monthly_breakdown.filter(m => monthStatus(m.month) === 'excluded');
  const activeMonths = mealAllowance.monthly_breakdown.filter(m => monthStatus(m.month) !== 'excluded');
  const monthTable = (rows: typeof expiredMonths) => (
      <Table
        dataSource={rows.map((m, i) => ({ ...m, key: i }))}
        columns={monthColumns}
        pagination={false}
        size="small"
        style={{ marginTop: 8 }}
        rowClassName={(record) => monthStatus(record.month) === 'excluded' ? 'row-excluded' : ''}
      />
  );

  // Construction order 2025: אש"ל against actual expenses, receipts and a written demand
  // within 6 months (user decision 11.12.2026: keep the rate, show a note)
  const hasNightsFrom2025 = mealAllowance.monthly_breakdown.some(m => (m.month[0] > 2025 || (m.month[0] === 2025 && m.month[1] >= 4)) && m.nights > 0);

  return (
    <Card
      extra={<BackgroundLink topic="meal_allowance" />}
      title={
        <Space>
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            אש״ל (לינה מחוץ לבית)
          </span>
          <LegalSourceTip topic="meal_allowance" />
          <RightClaimTag right="meal_allowance" />
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      {/* Summary Statistics */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>סה״כ לילות</span>}
            value={mealAllowance.grand_total_nights}
            formatter={numberFormatter(0)}
            valueStyle={{ color: 'var(--c-text)' }}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>שווי לפני התיישנות</span>}
            value={mealAllowance.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-accent)', fontWeight: 'bold' }}
          />
        </Col>
        {limitation && (
          <Col span={8}>
            <Statistic
              title={<span style={{ color: 'var(--c-text-2)' }}>שווי אחרי התיישנות</span>}
              value={limitation.claimable_amount || 0}
              formatter={moneyFormatter}
              suffix="₪"
              valueStyle={{ color: 'var(--c-warn)' }}
            />
            {limitation.excluded_amount !== undefined && limitation.excluded_amount > 0 && (
              <div style={{ fontSize: 12, color: 'var(--c-danger)', marginTop: 4 }}>
                התיישן: <span dir="ltr">{formatCurrency(limitation.excluded_amount)}</span>
              </div>
            )}
          </Col>
        )}
      </Row>

      {hasNightsFrom2025 && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message={'צו ההרחבה בענף הבנייה משנת 2025 (סעיף 16) מתנה את תשלום האש״ל, מיום 1.4.2025, בהוצאה בפועל, בקבלות ובדרישה בכתב בתוך 6 חודשים. כדאי לבדוק זאת לגבי הלילות מיום זה ואילך.'}
        />
      )}

      {/* Monthly breakdown */}
      <Collapse
        size="small"
        items={[
          {
            key: 'monthly',
            label: <span style={{ fontWeight: 500 }}>פירוט חודשי</span>,
            children: (
              <>
                {expiredMonths.length > 0 && (
                  <ExpiredDrawer
                    range={monthsRange(expiredMonths.map(m => m.month))}
                    amount={screen.expired_total}
                  >
                    {monthTable(expiredMonths)}
                  </ExpiredDrawer>
                )}
                {(activeMonths.length > 0 || expiredMonths.length === 0) && monthTable(activeMonths)}
              </>
            ),
          },
        ]}
      />
    </Card>
  );
};
