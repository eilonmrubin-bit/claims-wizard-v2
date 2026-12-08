import {
  Card,
  Table,
  Collapse,
  Statistic,
  Row,
  Col,
  Tooltip,
  Space,
  Alert,
} from 'antd';
import {
  ClockCircleOutlined,
  GiftOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import type { MealAllowanceMonthlyBreakdown, MealAllowanceResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth } from '../format';

// ====== Meal Allowance Breakdown ======

interface MealAllowanceBreakdownProps {
  mealAllowance: MealAllowanceResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

export const MealAllowanceBreakdown: React.FC<MealAllowanceBreakdownProps> = ({ mealAllowance, limitation, generalWindow }) => {
  // Helper: check if a month is within the limitation window
  const isMonthClaimable = (month: [number, number]): boolean => {
    if (!generalWindow?.effective_window_start) return true;
    const windowStart = new Date(generalWindow.effective_window_start);
    const monthStart = new Date(month[0], month[1] - 1, 1);
    return monthStart >= windowStart;
  };

  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => (
        isMonthClaimable(record.month)
          ? <Tooltip title="בתוך חלון ההתיישנות — ניתן לתבוע"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>
          : <Tooltip title="מחוץ לחלון ההתיישנות — התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>
      ),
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
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{record.nights.toFixed(1)}</span>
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
      render: (_: unknown, record: MealAllowanceMonthlyBreakdown) => {
        const excluded = !isMonthClaimable(record.month);
        return (
          <span
            className="ltr-number"
            style={{
              color: excluded ? 'var(--c-text-2)' : 'var(--c-accent)',
              textDecoration: excluded ? 'line-through' : 'none',
            }}
          >
            {formatCurrency(record.claim_amount)}
          </span>
        );
      },
    },
  ];

  if (!mealAllowance.entitled) {
    return (
      <Card
        title={
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            אש״ל (לינה באתר)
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
              ? 'אש״ל מגיע רק לעובדי בניין'
              : mealAllowance.not_entitled_reason === 'no_lodging_input'
                ? 'לא הוזנו תקופות לינה'
                : 'הזכות מושבתת'
          }
        />
      </Card>
    );
  }

  return (
    <Card
      title={
        <Space>
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            אש״ל (לינה באתר)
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
            title={<span style={{ color: 'var(--c-text-2)' }}>סה״כ לילות</span>}
            value={mealAllowance.grand_total_nights}
            precision={1}
            valueStyle={{ color: 'var(--c-text)' }}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>שווי לפני התיישנות</span>}
            value={mealAllowance.grand_total_value}
            precision={2}
            suffix="₪"
            valueStyle={{ color: 'var(--c-accent)', fontWeight: 'bold' }}
          />
        </Col>
        {limitation && (
          <Col span={8}>
            <Statistic
              title={<span style={{ color: 'var(--c-text-2)' }}>לאחר התיישנות</span>}
              value={limitation.claimable_amount || 0}
              precision={2}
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

      {/* Monthly breakdown */}
      <Collapse
        size="small"
        items={[
          {
            key: 'monthly',
            label: <span style={{ fontWeight: 500 }}>פירוט חודשי</span>,
            children: (
              <Table
                dataSource={mealAllowance.monthly_breakdown.map((m, i) => ({ ...m, key: i }))}
                columns={monthColumns}
                pagination={false}
                size="small"
                style={{ marginTop: 8 }}
                rowClassName={(record) => !isMonthClaimable(record.month) ? 'row-excluded' : ''}
              />
            ),
          },
        ]}
      />
    </Card>
  );
};
