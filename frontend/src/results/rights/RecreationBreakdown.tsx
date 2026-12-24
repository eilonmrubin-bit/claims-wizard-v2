import { useRightScreen } from '../presentationContext';
import { useState } from 'react';
import { plainReason } from '../whyNot';
import { Card, Statistic, Tag, Row, Col, Space, Alert, Button, Modal } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  GiftOutlined,
} from '@ant-design/icons';
import type { RecreationDayValueSegment, RecreationYearData, RecreationResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatDate, formatNumber, moneyFormatter, numberFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, PartialNotes, RightClaimTag } from '../ClaimStatus';
import { claimRowClass } from '../limitationStatus';
import type { ClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ============================================================================
// ו. RecreationBreakdown - פירוט דמי הבראה
// ============================================================================

const RECREATION_DAYS_TABLES: Record<string, { range: string; days: number }[]> = {
  general: [
    { range: '1', days: 5 },
    { range: '2–3', days: 6 },
    { range: '4–10', days: 7 },
    { range: '11–15', days: 8 },
    { range: '16–19', days: 9 },
    { range: '20+', days: 10 },
  ],
  construction: [
    { range: '1–2', days: 6 },
    { range: '3–4', days: 8 },
    { range: '5–10', days: 9 },
    { range: '11–15', days: 10 },
    { range: '16–19', days: 11 },
    { range: '20+', days: 12 },
  ],
  agriculture: [
    { range: '1–7', days: 7 },
    { range: '8', days: 8 },
    { range: '9', days: 9 },
    { range: '10–14', days: 10 },
    { range: '15+', days: 16 },
  ],
  metal: [
    { range: '1', days: 5 },
    { range: '2–3', days: 6 },
    { range: '4–8', days: 7 },
    { range: '9–10', days: 8 },
    { range: '11', days: 9 },
    { range: '12+', days: 10 },
  ],
  garages: [
    { range: '1', days: 5 },
    { range: '2–3', days: 6 },
    { range: '4–8', days: 7 },
    { range: '9–10', days: 8 },
    { range: '11', days: 9 },
    { range: '12+', days: 10 },
  ],
  wood: [
    { range: '1–5', days: 7 },
    { range: '6', days: 8 },
    { range: '7–19', days: 9 },
    { range: '20+', days: 10 },
  ],
  metal_large: [
    { range: '1', days: 5 },
    { range: '2–3', days: 6 },
    { range: '4–8', days: 7 },
    { range: '9–10', days: 8 },
    { range: '11', days: 9 },
    { range: '12+', days: 10 },
  ],
  halls: [
    { range: '1', days: 5 },
    { range: '2–5', days: 7 },
    { range: '6+', days: 10 },
  ],
  gardening: [
    { range: '1–7', days: 7 },
    { range: '8', days: 8 },
    { range: '9', days: 9 },
    { range: '10–14', days: 10 },
    { range: '15+', days: 16 },
  ],
  cleaning: [
    { range: '1–3', days: 7 },
    { range: '4–10', days: 9 },
    { range: '11–15', days: 10 },
    { range: '16–19', days: 11 },
    { range: '20–24', days: 12 },
    { range: '25+', days: 13 },
  ],
};

interface RecreationBreakdownProps {
  recreation: RecreationResult;
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
  filingDate?: string;
}

export const RecreationBreakdown: React.FC<RecreationBreakdownProps> = ({ recreation, limitation, generalWindow, filingDate: _filingDate }) => {
  const [showDaysTable, setShowDaysTable] = useState(false);
  const screen = useRightScreen('recreation');

  // The SSOT fraction (by employed days) decides; dates are only a fallback for old results
  // a year's status: SSOT layer 8 (presentation.screen.recreation, in the order of recreation.years)
  const yearStatus = (record: RecreationYearData): ClaimStatus =>
    screen.years[recreation.years.findIndex(y => y.year_start === record.year_start)]?.status ?? 'claimable';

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

  // Get the recreation days table for the current industry
  const daysTable = RECREATION_DAYS_TABLES[recreation.industry] || RECREATION_DAYS_TABLES.general;  // wood_large = general

  // Get seniority values used in this case for highlighting
  const usedSeniorities = recreation.years.map(y => y.seniority_years);

  if (!recreation.entitled) {
    return (
      <Card
        extra={<BackgroundLink topic="recreation" />}
        title={
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            דמי הבראה
            <LegalSourceTip topic="recreation" />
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
          message={recreation.not_entitled_reason ? plainReason(recreation.not_entitled_reason) : 'העובד אינו זכאי לדמי הבראה.'}
        />
      </Card>
    );
  }

  // Year details
  const yearColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: RecreationYearData) => <ClaimStatusIcon status={yearStatus(record)} />,
    },
    { title: 'שנה', dataIndex: 'year_number', key: 'year_number', width: 60 },
    {
      title: 'תקופה',
      key: 'period',
      render: (_: unknown, record: RecreationYearData) => (
        <span>
          {formatDate(record.year_start)} – {formatDate(record.year_end)}
          {record.is_partial && <Tag color="orange" style={{ marginRight: 4 }}>חלקית</Tag>}
        </span>
      ),
    },
    { title: 'ותק', dataIndex: 'seniority_years', key: 'seniority', width: 60 },
    { title: 'ימים לפי ותק', dataIndex: 'base_days', key: 'base_days', width: 90 },
    {
      title: 'היקף',
      key: 'scope',
      width: 80,
      render: (_: unknown, record: RecreationYearData) => (
        <span>{(record.avg_scope * 100).toFixed(0)}%</span>
      ),
    },
    {
      title: 'ימים מזכים',
      key: 'entitled_days',
      width: 100,
      render: (_: unknown, record: RecreationYearData) => (
        <span className="ltr-number">{formatNumber(record.entitled_days, 2)}</span>
      ),
    },
    {
      title: 'שווי',
      key: 'entitled_value',
      width: 100,
      render: (_: unknown, record: RecreationYearData) => (
        <ClaimAmount amount={record.entitled_value} status={yearStatus(record)} claimed={record.claimable_value} />
      ),
    },
  ];

  // Expand row to show segments if more than one
  const expandedRowRender = (record: RecreationYearData) => {
    if (record.segments.length <= 1) return null;

    const segmentColumns = [
      {
        title: 'תקופה',
        key: 'period',
        render: (_: unknown, seg: RecreationDayValueSegment) => (
          <span>{formatDate(seg.segment_start)} – {formatDate(seg.segment_end)}</span>
        ),
      },
      {
        title: 'ערך יום',
        key: 'day_value',
        render: (_: unknown, seg: RecreationDayValueSegment) => (
          <span className="ltr-number">{formatCurrency(seg.day_value)}</span>
        ),
      },
      {
        title: 'משקל',
        key: 'weight',
        render: (_: unknown, seg: RecreationDayValueSegment) => (
          <span>{(seg.weight * 100).toFixed(1)}%</span>
        ),
      },
      {
        title: 'שווי',
        key: 'segment_value',
        render: (_: unknown, seg: RecreationDayValueSegment) => (
          <span className="ltr-number">{formatCurrency(seg.segment_value)}</span>
        ),
      },
    ];

    return (
      <Table
        dataSource={record.segments.map((s, i) => ({ ...s, key: i }))}
        columns={segmentColumns}
        pagination={false}
        size="small"
        style={{ margin: 0 }}
      />
    );
  };

  // Helper to check if seniority falls in range
  const seniorityInRange = (seniority: number, range: string): boolean => {
    if (range.includes('+')) {
      const min = parseInt(range.replace('+', ''));
      return seniority >= min;
    }
    if (range.includes('–')) {
      const [minStr, maxStr] = range.split('–');
      return seniority >= parseInt(minStr) && seniority <= parseInt(maxStr);
    }
    return seniority === parseInt(range);
  };

  // Years wholly outside the limitation window go into a closed, greyed drawer
  const expiredYears = recreation.years.filter(y => yearStatus(y) === 'excluded');
  const activeYears = recreation.years.filter(y => yearStatus(y) !== 'excluded');
  const yearTable = (rows: RecreationYearData[]) => (
    <Table
      dataSource={rows.map(y => ({ ...y, key: y.year_number }))}
      columns={yearColumns}
      pagination={false}
      size="small"
      expandable={{
        expandedRowRender,
        rowExpandable: (record) => record.segments.length > 1,
      }}
      rowClassName={(record) => claimRowClass(yearStatus(record))}
    />
  );

  return (
    <>
    <Card
      extra={<BackgroundLink topic="recreation" />}
      title={
        <Space>
          <span>
            <GiftOutlined style={{ marginLeft: 8 }} />
            דמי הבראה — {industryLabels[recreation.industry] || recreation.industry}
          </span>
          <LegalSourceTip topic="recreation" />
          <RightClaimTag right="recreation" />
          <Button size="small" onClick={() => setShowDaysTable(true)}>
            טבלת ימי הבראה ▾
          </Button>
        </Space>
      }
      size="small"
      style={{
        borderRadius: 8,
        boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)',
        background: 'var(--c-surface-2)',
      }}
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Statistic
            title="סה״כ ימים"
            value={recreation.grand_total_days}
            formatter={numberFormatter(2)}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי לפני התיישנות"
            value={recreation.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? recreation.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>

      {recreation.industry_fallback_used && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="הענף לא נמצא בטבלה, ולכן החישוב נעשה לפי הטבלה הכללית."
        />
      )}

      {expiredYears.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears.flatMap(y => [Number(y.year_start.slice(0, 4)), Number(y.year_end.slice(0, 4))]))}
          amount={screen.expired_total}
        >
          {yearTable(expiredYears)}
        </ExpiredDrawer>
      )}
      {(activeYears.length > 0 || expiredYears.length === 0) && yearTable(activeYears)}
      <PartialNotes
        windowStart={generalWindow?.effective_window_start}
        rows={activeYears.filter(y => yearStatus(y) === 'partial' && y.claimable_value != null).map(y => ({
          label: `שנת העבודה ה-${y.year_number} (${formatDate(y.year_start)} – ${formatDate(y.year_end)})`,
          claimed: y.claimable_value as number,
          full: y.entitled_value,
          fraction: y.claimable_fraction,
        }))}
      />
    </Card>

    <Modal
      title={`טבלת ימי הבראה — ${industryLabels[recreation.industry] || recreation.industry}`}
      open={showDaysTable}
      onCancel={() => setShowDaysTable(false)}
      footer={null}
      width={400}
    >
      <Table
        dataSource={daysTable.map((row, i) => ({ ...row, key: i }))}
        columns={[
          {
            title: 'ותק (שנים שלמות)',
            dataIndex: 'range',
            key: 'range',
            // "1–5", "13+": numbers read left to right
            render: (v: string) => <span dir="ltr" style={{ unicodeBidi: 'isolate' }}>{v}</span>,
          },
          {
            title: 'ימי הבראה לשנה',
            dataIndex: 'days',
            key: 'days',
          },
        ]}
        rowClassName={(record) =>
          usedSeniorities.some(s => seniorityInRange(s, record.range))
            ? 'highlighted-row'
            : ''
        }
        pagination={false}
        size="small"
      />
    </Modal>
    </>
  );
};
