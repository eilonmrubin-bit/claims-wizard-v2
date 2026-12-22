import { Alert, Card, Collapse, Statistic, Row, Col, Space, Divider } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  CarOutlined,
} from '@ant-design/icons';
import type { TravelMonthlyBreakdown, TravelResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, PartialNotes } from '../ClaimStatus';
import { claimRowClass, combineClaimStatus, findPartialMonth, monthClaimStatus } from '../limitationStatus';
import type { ClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange, yearsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';

// ====== Travel Breakdown ======

const MISSING_LABELS: Record<string, string> = {
  route: 'מסלול הנסיעה',
  daily_cost: 'עלות נסיעה יומית',
  home_cost: 'עלות נסיעה הביתה, הלוך ושוב',
};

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
    metal: 'מתכת, חשמל ואלקטרוניקה',
    wood: 'עץ (עד 20 עובדים)',
    wood_large: 'עץ (מעל 20 עובדים)',
    metal_large: 'מתכת (מעל 20 עובדים)',
    garages: 'מוסכים',
    gardening: 'גננות ונוי',
    halls: 'אולמות וגני אירועים',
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

  const monthClaimed = (m: TravelMonthlyBreakdown): number => {
    const st = monthStatus(m.month);
    if (st === 'excluded') return 0;
    if (st === 'partial') return findPartialMonth(limitation?.partial_months, m.month)?.claimable_amount ?? m.claim_amount;
    return m.claim_amount;
  };
  const monthTable = (rows: TravelMonthlyBreakdown[]) => (
      <Table
        dataSource={rows.map((m, i) => ({ ...m, key: i }))}
        columns={monthColumns}
        pagination={false}
        size="small"
        rowClassName={(r) => claimRowClass(monthStatus(r.month))}
      />
  );

  // Months grouped by calendar year, like the other rights
  type TravelYear = { year: number; months: TravelMonthlyBreakdown[]; days: number; total: number; claimed: number; status: ClaimStatus };
  const travelYears: TravelYear[] = [];
  for (const m of travel.monthly_breakdown) {
    let y = travelYears.find(t => t.year === m.month[0]);
    if (!y) { y = { year: m.month[0], months: [], days: 0, total: 0, claimed: 0, status: 'claimable' }; travelYears.push(y); }
    y.months.push(m); y.days += m.travel_days; y.total += m.claim_amount; y.claimed += monthClaimed(m);
  }
  travelYears.sort((x, y) => x.year - y.year);
  for (const y of travelYears) y.status = combineClaimStatus(y.months.map(m => monthStatus(m.month)));

  const yearColumns = [
    { title: '', key: 'status', width: 32, render: (_: unknown, r: TravelYear) => <ClaimStatusIcon status={r.status} /> },
    { title: 'שנה', dataIndex: 'year', key: 'year', width: 80 },
    { title: 'חודשים', key: 'months', width: 80, render: (_: unknown, r: TravelYear) => r.months.length },
    { title: 'ימי נסיעה', key: 'days', width: 100, render: (_: unknown, r: TravelYear) => <span className="ltr-number">{formatNumber(r.days, 0)}</span> },
    { title: 'סכום', key: 'amount', render: (_: unknown, r: TravelYear) => <ClaimAmount amount={r.total} status={r.status} claimed={r.claimed} /> },
  ];
  const yearExpanded = (r: TravelYear) => {
    const expired = r.months.filter(m => monthStatus(m.month) === 'excluded');
    const active = r.months.filter(m => monthStatus(m.month) !== 'excluded');
    if (expired.length === 0 || active.length === 0) return monthTable(r.months);
    return (
      <>
        <ExpiredDrawer range={monthsRange(expired.map(m => m.month))}>{monthTable(expired)}</ExpiredDrawer>
        {monthTable(active)}
      </>
    );
  };
  const yearTable = (rows: TravelYear[]) => (
    <Table
      dataSource={rows.map(r => ({ ...r, key: r.year }))}
      columns={yearColumns}
      pagination={false}
      size="small"
      expandable={{ expandedRowRender: yearExpanded }}
      rowClassName={(r) => claimRowClass(r.status)}
    />
  );
  // The rate table changed during the employment: the card's single rate is the first one
  const rateChanged = new Set(travel.monthly_breakdown.filter(m => m.travel_days > 0)
    .map(m => (m.claim_amount / m.travel_days).toFixed(2))).size > 1;
  const expiredYears = travelYears.filter(y => y.status === 'excluded');
  const activeYears = travelYears.filter(y => y.status !== 'excluded');

  return (
    <Card
      title={
        <Space>
          <span>
            <CarOutlined style={{ marginLeft: 8 }} />
            דמי נסיעות — {industryLabels[travel.industry] || travel.industry}
          </span>
          <LegalSourceTip topic="travel" />
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      {(travel.missing_details ?? []).length > 0 && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message={`לא הוזנו: ${travel.missing_details!.map(k => MISSING_LABELS[k] ?? k).join('; ')}`}
          description={travel.missing_details!.some(k => k !== 'route')
            ? 'התעריף שבצו הוא תקרה, והתובע צריך להוכיח כמה שילם. בלי העלות, החישוב הוא לפי התעריף שבצו.'
            : 'התובע צריך להוכיח באילו קטעי דרך נסע ומה עלה כל קטע.'}
        />
      )}

      {/* Summary Statistics */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>שווי לפני התיישנות</span>}
            value={travel.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-text)' }}
          />
          <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 4 }}>
            {formatNumber(travel.grand_total_travel_days, 0)} ימי נסיעה
          </div>
        </Col>
        <Col span={8}>
          <Statistic
            title={<span style={{ color: 'var(--c-text-2)' }}>{rateChanged ? 'תעריף יומי בתחילת העבודה' : 'תעריף יומי'}</span>}
            value={travel.daily_rate}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-text)' }}
          />
        </Col>
        {limitation && (
          <Col span={8}>
            <Statistic
              title={<span style={{ color: 'var(--c-text-2)' }}>שווי אחרי התיישנות</span>}
              value={limitation.claimable_amount || 0}
              formatter={moneyFormatter}
              suffix="₪"
              valueStyle={{ color: 'var(--c-ok)' }}
            />
            {limitation.excluded_amount !== undefined && limitation.excluded_amount > 0 && (
              <div style={{ fontSize: 12, color: 'var(--c-danger)', marginTop: 4 }}>
                התיישן: <span dir="ltr">{formatCurrency(limitation.excluded_amount)}</span>
              </div>
            )}
          </Col>
        )}
      </Row>

      {/* Halls: split work days paid twice (order §60) */}
      {(travel.split_days ?? 0) > 0 && (
        <div style={{ padding: '8px 12px', background: 'rgba(154, 123, 47, 0.1)', borderRadius: 6, marginBottom: 16, fontSize: 14 }}>
          {formatNumber(travel.split_days ?? 0, 0)} ימי עבודה מפוצלים (שתי משמרות באותו יום) חושבו בדמי נסיעה כפולים, לפי סעיף 60 לצו ההרחבה.
        </div>
      )}

      {/* Construction info row */}
      {travel.industry === 'construction' && (
        <div style={{
          padding: '8px 12px',
          background: 'rgba(154, 123, 47, 0.1)',
          borderRadius: 6,
          marginBottom: 16,
          fontSize: 14,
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
            label: <span style={{ fontWeight: 500 }}>פירוט לפי שנים וחודשים</span>,
            children: (
              <>
                {expiredYears.length > 0 && (
                  <ExpiredDrawer
                    range={yearsRange(expiredYears.map(y => y.year))}
                    amount={expiredYears.reduce((sum, y) => sum + y.total, 0)}
                  >
                    {yearTable(expiredYears)}
                  </ExpiredDrawer>
                )}
                {(activeYears.length > 0 || expiredYears.length === 0) && yearTable(activeYears)}
                <PartialNotes
                  windowStart={windowStart}
                  rows={activeYears.filter(y => y.status === 'partial').map(y => ({ label: `שנת ${y.year}`, claimed: y.claimed, full: y.total }))}
                />
              </>
            ),
          },
        ]}
      />
    </Card>
  );
};
