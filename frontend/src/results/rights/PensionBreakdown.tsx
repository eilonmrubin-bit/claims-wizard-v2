import { useState } from 'react';
import { Card, Statistic, Tag, Row, Col, Space, Alert } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  SafetyOutlined,
} from '@ant-design/icons';
import type { PensionMonthData, PensionResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatDate, formatMonth, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, PartialNotes } from '../ClaimStatus';
import { claimRowClass, combineClaimStatus, findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange, yearsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';

// ============================================================================
// ז. PensionBreakdown - פירוט פנסיה
// ============================================================================


interface PensionBreakdownProps {
  pension: PensionResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
  filingDate?: string;
}

export const PensionBreakdown: React.FC<PensionBreakdownProps> = ({ pension, limitation, generalWindow, filingDate: _filingDate }) => {
  const [expandedYears, setExpandedYears] = useState<number[]>([]);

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

  if (!pension.entitled) {
    return (
      <Card
        title={
          <span>
            <SafetyOutlined style={{ marginLeft: 8 }} />
            פנסיה
            <LegalSourceTip topic="pension" />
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
          message="העובד אינו זכאי לפנסיה, כי הזכות בוטלה."
        />
      </Card>
    );
  }

  // Group months by year for collapsible display
  const monthsByYear: Record<number, PensionMonthData[]> = {};
  for (const m of pension.months) {
    const year = m.month[0];
    if (!monthsByYear[year]) monthsByYear[year] = [];
    monthsByYear[year].push(m);
  }
  const years = Object.keys(monthsByYear).map(Number).sort((a, b) => a - b);

  const windowStart = generalWindow?.effective_window_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);
  const isMonthClaimable = (month: [number, number]): boolean => monthStatus(month) !== 'excluded';
  const yearStatus = (year: number) => combineClaimStatus((monthsByYear[year] || []).map(m => monthStatus(m.month)));

  // Claimed part of a month (SSOT partial_months for a month cut by the window)
  const monthClaimed = (m: PensionMonthData): number => {
    const st = monthStatus(m.month);
    if (st === 'excluded') return 0;
    if (st === 'partial') return findPartialMonth(limitation?.partial_months, m.month)?.claimable_amount ?? m.month_value;
    return m.month_value;
  };

  // Calculate yearly summaries
  const yearSummaries = years.map(year => {
    const yearMonths = monthsByYear[year];
    const totalValue = yearMonths.reduce((sum, m) => sum + m.month_value, 0);
    const avgSalary = yearMonths.reduce((sum, m) => sum + m.salary_monthly, 0) / yearMonths.length;
    const avgRate = yearMonths.reduce((sum, m) => sum + m.pension_rate, 0) / yearMonths.length;
    return {
      year,
      monthsCount: yearMonths.length,
      totalValue,
      claimedValue: yearMonths.reduce((sum, m) => sum + monthClaimed(m), 0),
      avgSalary,
      avgRate,
    };
  });

  // Cleaning order §9(b): pension also on recreation, OT / rest-day pay and travel
  const hasAdditions = pension.months.some(m =>
    (m.recreation_addition ?? 0) + (m.ot_addition ?? 0) + (m.travel_addition ?? 0) + (m.seniority_bonus_addition ?? 0) > 0);

  // Month columns for expanded view
  const monthColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: PensionMonthData) => <ClaimStatusIcon status={monthStatus(record.month)} />,
    },
    {
      title: 'חודש',
      key: 'month',
      width: 120,
      render: (_: unknown, record: PensionMonthData) => formatMonth(record.month),
    },
    {
      title: 'שכר חודשי',
      key: 'salary',
      width: 120,
      render: (_: unknown, record: PensionMonthData) => (
        <span className="ltr-number">{formatCurrency(record.salary_monthly)}</span>
      ),
    },
    {
      title: 'היקף משרה',
      key: 'scope',
      width: 80,
      render: (_: unknown, record: PensionMonthData) => (
        <span>{(record.job_scope * 100).toFixed(0)}%</span>
      ),
    },
    {
      title: 'שיעור',
      key: 'rate',
      width: 80,
      render: (_: unknown, record: PensionMonthData) => (
        <span>{(record.pension_rate * 100).toFixed(1)}%</span>
      ),
    },
    ...(hasAdditions ? [
      {
        title: 'על השכר',
        key: 'base',
        width: 90,
        render: (_: unknown, record: PensionMonthData) => (
          <span className="ltr-number">{formatCurrency(record.base_value ?? record.month_value)}</span>
        ),
      },
      {
        title: 'על הבראה',
        key: 'rec',
        width: 90,
        render: (_: unknown, record: PensionMonthData) => (
          <span className="ltr-number">{formatCurrency(record.recreation_addition ?? 0)}</span>
        ),
      },
      {
        title: 'על שעות נוספות ומנוחה',
        key: 'ot',
        width: 110,
        render: (_: unknown, record: PensionMonthData) => (
          <span className="ltr-number">{formatCurrency(record.ot_addition ?? 0)}</span>
        ),
      },
      {
        title: 'על תוספת ותק',
        key: 'sb',
        width: 90,
        render: (_: unknown, record: PensionMonthData) => (
          <span className="ltr-number">{formatCurrency(record.seniority_bonus_addition ?? 0)}</span>
        ),
      },
      {
        title: 'על נסיעות',
        key: 'travel',
        width: 90,
        render: (_: unknown, record: PensionMonthData) => (
          <span className="ltr-number">{formatCurrency(record.travel_addition ?? 0)}</span>
        ),
      },
    ] : []),
    {
      title: 'שווי',
      key: 'value',
      width: 100,
      render: (_: unknown, record: PensionMonthData) => (
        <ClaimAmount
          amount={record.month_value}
          status={monthStatus(record.month)}
          partial={findPartialMonth(limitation?.partial_months, record.month)}
        />
      ),
    },
  ];

  // Year columns for summary table
  const yearColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: typeof yearSummaries[0]) => <ClaimStatusIcon status={yearStatus(record.year)} />,
    },
    { title: 'שנה', dataIndex: 'year', key: 'year', width: 80 },
    { title: 'חודשים', dataIndex: 'monthsCount', key: 'months', width: 80 },
    {
      title: 'שיעור ממוצע',
      key: 'avgRate',
      width: 100,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span>{(record.avgRate * 100).toFixed(1)}%</span>
      ),
    },
    {
      title: 'שכר ממוצע',
      key: 'avgSalary',
      width: 120,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <span className="ltr-number">{formatCurrency(record.avgSalary)}</span>
      ),
    },
    {
      title: 'שווי',
      key: 'totalValue',
      width: 120,
      render: (_: unknown, record: typeof yearSummaries[0]) => (
        <ClaimAmount amount={record.totalValue} status={yearStatus(record.year)} claimed={record.claimedValue} />
      ),
    },
  ];

  // Expandable row to show monthly breakdown
  // Months of a partly time-barred year: the expired ones go into a closed, greyed drawer
  const expandedRowRender = (record: typeof yearSummaries[0]) => {
    const yearMonths = monthsByYear[record.year];
    const expired = yearMonths.filter(m => monthStatus(m.month) === 'excluded');
    const active = yearMonths.filter(m => monthStatus(m.month) !== 'excluded');
    const monthTable = (rows: typeof yearMonths) => (
      <Table
        dataSource={rows.map((m, i) => ({ ...m, key: i }))}
        columns={monthColumns}
        pagination={false}
        size="small"
        style={{ margin: 0 }}
        rowClassName={(record) => claimRowClass(monthStatus(record.month))}
      />
    );
    if (expired.length === 0 || active.length === 0) return monthTable(yearMonths);
    return (
      <>
        <ExpiredDrawer range={monthsRange(expired.map(m => m.month))}>{monthTable(expired)}</ExpiredDrawer>
        {monthTable(active)}
      </>
    );
  };

  // Get unique pension rates from claimable months only
  const claimableMonths = pension.months.filter(m => isMonthClaimable(m.month));
  const uniqueRates = [...new Set(claimableMonths.map(m => m.pension_rate))].sort((a, b) => a - b);
  const ratesLabel = uniqueRates.length > 0
    ? uniqueRates.map(r => `${(r * 100).toFixed(1)}%`).join(' / ')
    : '';

  // Years wholly outside the limitation window go into a closed, greyed drawer
  const expiredYears = yearSummaries.filter(y => yearStatus(y.year) === 'excluded');
  const activeYears = yearSummaries.filter(y => yearStatus(y.year) !== 'excluded');
  const yearTable = (rows: typeof yearSummaries) => (
    <Table
      dataSource={rows.map(s => ({ ...s, key: s.year }))}
      columns={yearColumns}
      pagination={false}
      size="small"
      expandable={{
        expandedRowRender,
        rowExpandable: () => true,
        expandedRowKeys: expandedYears,
        onExpand: (expanded, record) => {
          setExpandedYears(expanded
            ? [...expandedYears, record.year]
            : expandedYears.filter(y => y !== record.year)
          );
        },
      }}
      rowClassName={(record) => claimRowClass(yearStatus(record.year))}
    />
  );

  return (
    <Card
      title={
        <Space>
          <span>
            <SafetyOutlined style={{ marginLeft: 8 }} />
            פנסיה — {industryLabels[pension.industry] || pension.industry}
          </span>
          <LegalSourceTip topic="pension" />
          {ratesLabel && <Tag color="gold">{ratesLabel}</Tag>}
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      {(pension.restarts_after_long_break ?? []).length > 0 && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message={`הפסקה של יותר מ-6 חודשים לפני ${pension.restarts_after_long_break!.map(d => formatDate(d)).join(', ')}`}
          description="הנתבעת עשויה לטעון שהחלה תקופת המתנה חדשה לפנסיה. החישוב סופר תקופת המתנה אחת, מתחילת העבודה הראשונה."
        />
      )}

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic
            title="סה״כ חודשים"
            value={pension.months.length}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי לפני התיישנות"
            value={pension.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? pension.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>

      {hasAdditions && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message="לפי סעיף 9 לצו ההרחבה בענף הניקיון, ההפרשה לפנסיה היא גם על דמי ההבראה (7.5%), על התשלום בעד שעות נוספות ועבודה ביום המנוחה (7.5%) ועל דמי הנסיעה (5%), וגם על תוספת הוותק (7.5%)."
        />
      )}
      {expiredYears.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears.map(y => y.year))}
          amount={expiredYears.reduce((sum, y) => sum + y.totalValue, 0)}
        >
          {yearTable(expiredYears)}
        </ExpiredDrawer>
      )}
      {(activeYears.length > 0 || expiredYears.length === 0) && yearTable(activeYears)}
      <PartialNotes
        windowStart={windowStart}
        rows={activeYears.filter(y => yearStatus(y.year) === 'partial').map(y => ({
          label: `שנת ${y.year}`, claimed: y.claimedValue, full: y.totalValue,
        }))}
      />
    </Card>
  );
};
