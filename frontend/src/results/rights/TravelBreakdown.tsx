import { Card, Collapse, Statistic, Row, Col, Space, Divider } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  CarOutlined,
} from '@ant-design/icons';
import type { TravelMonthlyBreakdown, TravelResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';

// ====== Travel Breakdown ======

interface TravelBreakdownProps {
  travel: TravelResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

export const TravelBreakdown: React.FC<TravelBreakdownProps> = ({ travel, limitation, generalWindow }) => {
  const industryLabels: Record<string, string> = {
    general: 'כללי',
    construction: 'בנייה',
    agriculture: 'חקלאות',
    cleaning: 'ניקיון',
  };

  const windowStart = generalWindow?.effective_window_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);

  // Get lodging description
  const getLodgingDescription = (): string => {
    return travel.has_lodging ? 'עם לינה באתר' : 'ללא לינה';
  };

  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: TravelMonthlyBreakdown) => <ClaimStatusIcon status={monthStatus(record.month)} />,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חודש</span>,
      key: 'month',
      render: (_: unknown, record: TravelMonthlyBreakdown) => (
        <span style={{ color: 'var(--c-text)' }}>{formatMonth(record.month)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>ימי נסיעה</span>,
      key: 'travel_days',
      render: (_: unknown, record: TravelMonthlyBreakdown) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{record.travel_days}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>סכום</span>,
      key: 'amount',
      render: (_: unknown, record: TravelMonthlyBreakdown) => (
        <ClaimAmount amount={record.claim_amount} status={monthStatus(record.month)} partial={findPartialMonth(limitation?.partial_months, record.month)} />
      ),
    },
  ];

  // Months wholly outside the limitation window go into a closed, greyed drawer
  const expiredMonths = travel.monthly_breakdown.filter(m => monthStatus(m.month) === 'excluded');
  const activeMonths = travel.monthly_breakdown.filter(m => monthStatus(m.month) !== 'excluded');
  const monthTable = (rows: typeof expiredMonths) => (
      <Table
        dataSource={rows.map((m, i) => ({ ...m, key: i }))}
        columns={monthColumns}
        pagination={false}
        size="small"
        style={{ marginTop: 8 }}
      />
  );

  return (
    <Card
      title={
        <Space>
          <span>
            <CarOutlined style={{ marginLeft: 8 }} />
            דמי נסיעות — {industryLabels[travel.industry] || travel.industry}
          </span>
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
            title={<span style={{ color: 'var(--c-text-2)' }}>סה״כ זכאות</span>}
            value={travel.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-accent)', fontWeight: 'bold' }}
          />
          <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 4 }}>
            סה״כ ימי נסיעה: <span dir="ltr">{travel.grand_total_travel_days}</span>
          </div>
        </Col>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>תעריף יומי</span>}
            value={travel.daily_rate}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-text)' }}
          />
        </Col>
        {limitation && (
          <Col span={8}>
            <Statistic
              title={<span style={{ color: 'var(--c-text-2)' }}>לאחר התיישנות</span>}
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

      {/* Construction info row */}
      {travel.industry === 'construction' && (
        <div style={{
          padding: '8px 12px',
          background: 'rgba(154, 123, 47, 0.1)',
          borderRadius: 6,
          marginBottom: 16,
          fontSize: 13,
        }}>
          <Space split={<Divider type="vertical" />}>
            <span>תעריף: <strong>{formatCurrency(travel.daily_rate)}</strong>/יום</span>
            {travel.distance_km !== null && (
              <span>מרחק: <strong>{travel.distance_km >= 40 ? '40 ק״מ ומעלה' : 'מתחת ל-40 ק״מ'}</strong></span>
            )}
            <span>{getLodgingDescription()}</span>
          </Space>
        </div>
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
                    amount={expiredMonths.reduce((sum, m) => sum + m.claim_amount, 0)}
                  >
                    {monthTable(expiredMonths)}
                  </ExpiredDrawer>
                )}
                {monthTable(activeMonths)}
              </>
            ),
          },
        ]}
      />
    </Card>
  );
};
