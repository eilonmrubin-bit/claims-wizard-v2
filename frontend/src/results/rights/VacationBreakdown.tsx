import { useRightScreen } from '../presentationContext';
import { useState } from 'react';
import VacationUsedDays from '../../components/VacationUsedDays';
import { sameUsedDays } from '../../utils/vacationUsedDays';
import type { VacationUsedDaysValue } from '../../utils/vacationUsedDays';
import { Card, Statistic, Tag, Row, Col, Tooltip, Typography, Space, Alert, Button, Modal, Divider } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  CalendarOutlined,
} from '@ant-design/icons';
import type { VacationWeekTypeSegment, VacationYearData, VacationResult, LimitationWindow, LimitationRightResult } from '../types';
import { formatCurrency, formatDate, formatDurationDisplay, formatNumber, moneyFormatter, numberFormatter } from '../format';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { ClaimAmount, ClaimStatusIcon, PartialNotes, RightClaimTag } from '../ClaimStatus';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

const { Text } = Typography;

// ============================================================================
// ח. VacationBreakdown - פירוט חופשה שנתית
// ============================================================================

const VACATION_DAYS_TABLES: Record<string, { range: string; five_day: number; six_day: number }[]> = {
  general: [
    { range: '1–5',  five_day: 12, six_day: 14 },
    { range: '6',    five_day: 14, six_day: 16 },
    { range: '7',    five_day: 15, six_day: 18 },
    { range: '8',    five_day: 16, six_day: 19 },
    { range: '9',    five_day: 17, six_day: 20 },
    { range: '10',   five_day: 18, six_day: 21 },
    { range: '11',   five_day: 19, six_day: 22 },
    { range: '12',   five_day: 20, six_day: 23 },
    { range: '13+',  five_day: 20, six_day: 24 },
  ],
  construction: [
    { range: '1–2',  five_day: 10, six_day: 12 },
    { range: '3',    five_day: 11, six_day: 13 },
    { range: '4',    five_day: 14, six_day: 16 },
    { range: '5',    five_day: 15, six_day: 18 },
    { range: '6–7',  five_day: 17, six_day: 19 },
    { range: '8',    five_day: 17, six_day: 19 },
    { range: '9+',   five_day: 23, six_day: 26 },
  ],
  construction_55plus: [
    { range: '11+',  five_day: 24, six_day: 28 },
  ],
  agriculture: [
    { range: '1–3',  five_day: 12, six_day: 12 },
    { range: '4–6',  five_day: 16, six_day: 16 },
    { range: '7–9',  five_day: 20, six_day: 20 },
    { range: '10',   five_day: 24, six_day: 24 },
    { range: '11+',  five_day: 26, six_day: 26 },
  ],
  metal: [
    { range: '1–2',  five_day: 10, six_day: 12 },
    { range: '3–4',  five_day: 11, six_day: 13 },
    { range: '5',  five_day: 12, six_day: 14 },
    { range: '6–8',  five_day: 17, six_day: 19 },
    { range: '9+',  five_day: 23, six_day: 26 },
  ],
  garages: [
    { range: '1–2',  five_day: 10, six_day: 12 },
    { range: '3–4',  five_day: 11, six_day: 13 },
    { range: '5',  five_day: 12, six_day: 14 },
    { range: '6–8',  five_day: 17, six_day: 19 },
    { range: '9+',  five_day: 23, six_day: 26 },
  ],
  halls: [
    { range: '1–2',  five_day: 10, six_day: 12 },
    { range: '3–4',  five_day: 11, six_day: 13 },
    { range: '5',  five_day: 12, six_day: 14 },
    { range: '6–8',  five_day: 17, six_day: 19 },
    { range: '9+',  five_day: 23, six_day: 26 },
  ],
  wood: [
    { range: '1–2',  five_day: 12, six_day: 12 },
    { range: '3–4',  five_day: 13, six_day: 13 },
    { range: '5',  five_day: 14, six_day: 14 },
    { range: '6–8',  five_day: 19, six_day: 19 },
    { range: '9+',  five_day: 26, six_day: 26 },
  ],
  metal_large: [
    { range: '1–2',  five_day: 12, six_day: 12 },
    { range: '3–4',  five_day: 13, six_day: 13 },
    { range: '5',  five_day: 14, six_day: 14 },
    { range: '6–8',  five_day: 19, six_day: 19 },
    { range: '9+',  five_day: 26, six_day: 26 },
  ],
  wood_large: [
    { range: '1–2',  five_day: 12, six_day: 12 },
    { range: '3–4',  five_day: 13, six_day: 13 },
    { range: '5',  five_day: 14, six_day: 14 },
    { range: '6–8',  five_day: 19, six_day: 19 },
    { range: '9+',  five_day: 26, six_day: 26 },
  ],
  cleaning: [
    { range: '1–2',  five_day: 10, six_day: 12 },
    { range: '3–4',  five_day: 11, six_day: 13 },
    { range: '5',    five_day: 13, six_day: 15 },
    { range: '6',    five_day: 18, six_day: 20 },
    { range: '7–8',  five_day: 19, six_day: 21 },
    { range: '9+',   five_day: 23, six_day: 26 },
  ],
};

// Adjustment panel on the results screen: edit the used-days input and recalculate
const VacationUsedDaysPanel: React.FC<{
  vacation: VacationResult;
  usedDays: VacationUsedDaysValue;
  /** The used-days input that produced the displayed result */
  appliedUsedDays?: VacationUsedDaysValue;
  onApply: (next: VacationUsedDaysValue) => void;
  recalculating?: boolean;
}> = ({ vacation, usedDays, appliedUsedDays, onApply, recalculating }) => {
  const [usedDraft, setUsedDraft] = useState<VacationUsedDaysValue>(usedDays);
  // Compare with what the displayed figures were calculated with, not only with the form
  const usedDraftChanged = !sameUsedDays(usedDraft, appliedUsedDays ?? usedDays);
  const deducting = !!vacation.deduct_used_days;
  const onApplyUsedDays = onApply;
  return (
        <div className="used-days-panel">
          <VacationUsedDays value={usedDraft} onChange={setUsedDraft} disabled={recalculating} />
          {(usedDraftChanged || deducting) && (
            <div className="used-days-panel-actions">
              {usedDraftChanged && (
                <Button type="primary" size="small" loading={recalculating} onClick={() => onApplyUsedDays(usedDraft)}>
                  עדכן חישוב
                </Button>
              )}
              {deducting && !usedDraftChanged && (
                <span style={{ color: 'var(--c-text-2)', fontSize: 14 }}>
                  נוכו <span className="ltr-number">{formatNumber(vacation.grand_total_used_days ?? 0, 2)}</span> ימים
                  {' '}בשווי <span className="ltr-number">{formatCurrency(vacation.grand_total_used_value)}</span>
                  {' '}({vacation.used_days_order === 'oldest_first' ? 'מכל השנים, מהישנה' : 'משנות התביעה בלבד'})
                </span>
              )}
            </div>
          )}
          {deducting && !usedDraftChanged && (vacation.used_days_unallocated ?? 0) > 0 && (
            <Alert
              style={{ marginTop: 10 }}
              type="warning"
              showIcon
              message={`הוזנו יותר ימים ממה שאפשר לנכות. ${formatNumber(vacation.used_days_unallocated ?? 0, 2)} ימים לא נוכו.`}
            />
          )}
        </div>
  );
};

interface VacationBreakdownProps {
  vacation: VacationResult;
  limitation?: LimitationRightResult;
  vacationWindow?: LimitationWindow;
  /** Last day of employment: the vacation window counts back from it */
  employmentEnd?: string;
  usedDays?: VacationUsedDaysValue;
  appliedUsedDays?: VacationUsedDaysValue;
  onApplyUsedDays?: (next: VacationUsedDaysValue) => void;
  recalculating?: boolean;
}

export const VacationBreakdown: React.FC<VacationBreakdownProps> = ({ vacation, limitation, vacationWindow, employmentEnd, usedDays, appliedUsedDays, onApplyUsedDays, recalculating }) => {
  const [showDaysTable, setShowDaysTable] = useState(false);
  const screen = useRightScreen('vacation');
  const deducting = !!vacation.deduct_used_days;
  // ISO dates compare as text
  const vacationLapsed = !!(vacationWindow && employmentEnd
    && vacationWindow.effective_window_start.slice(0, 10) > employmentEnd.slice(0, 10));

  const industryLabels: Record<string, string> = {
    general: 'כללי',
    construction: 'בנייה',
    cleaning: 'ניקיון',
    agriculture: 'חקלאות',
    metal: 'מתכת, חשמל ואלקטרוניקה',
    wood: 'עץ (עד 20 עובדים)',
    wood_large: 'עץ (מעל 20 עובדים)',
    metal_large: 'מתכת (מעל 20 עובדים)',
    garages: 'מוסכים',
    gardening: 'גננות ונוי',
    halls: 'אולמות וגני אירועים',
  };

  const seniorityBasisLabels: Record<string, string> = {
    employer: 'אצל המעסיק',
    industry: 'ענפי',
  };

  const weekTypeLabels: Record<string, string> = {
    five_day: '5 ימים',
    six_day: '6 ימים',
  };

  // Get the vacation days table for the current industry
  const daysTable = VACATION_DAYS_TABLES[vacation.industry === 'gardening' ? 'agriculture' : vacation.industry] || VACATION_DAYS_TABLES.general;

  // Get seniority values used in this case for highlighting
  const usedSeniorities = vacation.years.map(y => y.seniority_years);

  // Check if any year uses 55+ table (for construction)
  const has55Plus = vacation.years.some(y => y.is_55_plus || y.age_55_split);

  // Check if a year is claimable (within limitation window) - uses backend-computed claimable_fraction
  const isYearClaimable = (year: VacationYearData): boolean => {
    if (year.claimable_fraction === null || year.claimable_fraction === undefined) return true;
    return year.claimable_fraction > 0;
  };

  // Check if a year is partially claimable (split by limitation boundary)
  const isYearPartiallyClaimable = (year: VacationYearData): boolean => {
    const f = year.claimable_fraction;
    return f != null && f > 0 && f < 1;
  };

  if (!vacation.entitled) {
    return (
      <Card
        extra={<BackgroundLink topic="vacation" />}
        title={
          <span>
            <CalendarOutlined style={{ marginLeft: 8 }} />
            חופשה שנתית
            <LegalSourceTip topic="vacation" />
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
          message="לא זכאי לחופשה שנתית"
        />
      </Card>
    );
  }

  // Year columns
  const yearColumns = [
    {
      title: '',
      key: 'status',
      width: 32,
      render: (_: unknown, record: VacationYearData) => (
        <ClaimStatusIcon status={!isYearClaimable(record) ? 'excluded' : isYearPartiallyClaimable(record) ? 'partial' : 'claimable'} />
      ),
    },
    { title: 'שנה', dataIndex: 'year', key: 'year', width: 60 },
    {
      title: 'תקופה',
      key: 'period',
      render: (_: unknown, record: VacationYearData) => (
        <span>
          {formatDate(record.year_start)} – {formatDate(record.year_end)}
          {record.is_partial && (
            <Tooltip title={record.partial_description}>
              <Tag color="orange" style={{ marginRight: 4 }}>שנה חלקית</Tag>
            </Tooltip>
          )}
          {record.youth_days && (
            <Tooltip title={record.turned_18
              ? `עד ${formatDate(record.turned_18)}, היום שבו מלאו לעובד 18, מכסת החופשה היא 18 ימים קלנדריים לפחות. השנה חולקה ביום הזה.`
              : 'מכסת החופשה לעובד מתחת לגיל 18 היא 18 ימים קלנדריים לשנה לפחות.'}
            >
              <Tag color="gold" style={{ marginRight: 4 }}>מתחת לגיל 18</Tag>
            </Tooltip>
          )}
          {(record.is_55_plus || record.age_55_split) && (
            <Tooltip title={record.age_55_split ? 'פיצול לפי גיל 55 באמצע השנה' : 'כל השנה חושבה לפי טבלת גיל 55+'}>
              <Tag color="purple" style={{ marginRight: 4 }}>גיל 55+</Tag>
            </Tooltip>
          )}
        </span>
      ),
    },
    { title: 'ותק', dataIndex: 'seniority_years', key: 'seniority', width: 60 },
    {
      title: 'ימים לפי ותק',
      key: 'weighted_base_days',
      width: 90,
      render: (_: unknown, record: VacationYearData) => (
        <span className="ltr-number">{record.weighted_base_days.toFixed(2)}</span>
      ),
    },
    {
      title: 'ימים מזכים',
      key: 'entitled_days',
      width: 100,
      render: (_: unknown, record: VacationYearData) => (
        <span className="ltr-number">{record.entitled_days.toFixed(2)}</span>
      ),
    },
    {
      title: 'שכר יומי',
      key: 'avg_daily_salary',
      width: 100,
      render: (_: unknown, record: VacationYearData) => (
        <span className="ltr-number">{formatCurrency(record.avg_daily_salary)}</span>
      ),
    },
    ...(deducting ? [{
      title: 'נוצלו',
      key: 'used_days_applied',
      width: 80,
      render: (_: unknown, record: VacationYearData) => (
        record.used_days_applied
          ? <span className="ltr-number">{record.used_days_applied.toFixed(2)}</span>
          : <span style={{ color: 'var(--c-text-2)' }}>—</span>
      ),
    }] : []),
    {
      title: 'שווי',
      key: 'year_value',
      width: 120,
      render: (_: unknown, record: VacationYearData) => {
        const excluded = !isYearClaimable(record);
        const partial = isYearPartiallyClaimable(record);
        // after limitation and used days: SSOT (layer 5 claimable_value)
        const claimableValue = record.claimable_value ?? record.year_value;
        const shownValue = deducting ? (record.net_value ?? record.year_value) : record.year_value;
        return (
          <span>
            {partial && <ClaimAmount amount={shownValue} status="partial" claimed={claimableValue} />}
            {!partial && (
              <span
                className="ltr-number"
                style={{
                  color: excluded ? 'var(--c-text-2)' : 'var(--c-accent)',
                  textDecoration: excluded ? 'line-through' : 'none',
                }}
              >
                {formatCurrency(excluded ? shownValue : claimableValue)}
              </span>
            )}
          </span>
        );
      },
    },
  ];

  // Expand row to show week type segments if more than one
  const expandedRowRender = (record: VacationYearData) => {
    if (record.week_type_segments.length <= 1) return null;

    const segmentColumns = [
      {
        title: 'תקופה',
        key: 'period',
        render: (_: unknown, seg: VacationWeekTypeSegment) => (
          <span>{formatDate(seg.segment_start)} – {formatDate(seg.segment_end)}</span>
        ),
      },
      {
        title: 'סוג שבוע',
        key: 'week_type',
        render: (_: unknown, seg: VacationWeekTypeSegment) => (
          <Tag color={seg.week_type === 'five_day' ? 'blue' : 'green'}>
            {weekTypeLabels[seg.week_type] || seg.week_type}
          </Tag>
        ),
      },
      {
        title: 'משקל',
        key: 'weight',
        render: (_: unknown, seg: VacationWeekTypeSegment) => (
          <span>{(seg.weight * 100).toFixed(1)}%</span>
        ),
      },
      {
        title: 'ימי בסיס',
        key: 'base_days',
        dataIndex: 'base_days',
      },
      {
        title: 'ימים משוקללים',
        key: 'weighted_days',
        render: (_: unknown, seg: VacationWeekTypeSegment) => (
          <span className="ltr-number">{seg.weighted_days.toFixed(2)}</span>
        ),
      },
    ];

    return (
      <Table
        dataSource={record.week_type_segments.map((s, i) => ({ ...s, key: i }))}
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
  const expiredYears = vacation.years.filter(y => !isYearClaimable(y));
  const activeYears = vacation.years.filter(y => isYearClaimable(y));
  const yearTable = (rows: VacationYearData[]) => (
    <Table
      dataSource={rows.map(y => ({ ...y, key: y.year }))}
      columns={yearColumns}
      pagination={false}
      size="small"
      expandable={{
        expandedRowRender,
        rowExpandable: (record) => record.week_type_segments.length > 1,
      }}
      rowClassName={(record) => isYearClaimable(record) ? '' : 'vacation-year-excluded'}
    />
  );

  return (
    <>
    <Card
      extra={<BackgroundLink topic="vacation" />}
      title={
        <Space>
          <span>
            <CalendarOutlined style={{ marginLeft: 8 }} />
            חופשה שנתית — {industryLabels[vacation.industry] || vacation.industry}
            {vacation.seniority_basis && (
              <Tag color="gold" style={{ marginRight: 8 }}>
                ותק {seniorityBasisLabels[vacation.seniority_basis] || vacation.seniority_basis}
              </Tag>
            )}
          </span>
          <LegalSourceTip topic="vacation" />
          <RightClaimTag right="vacation" />
          <Button size="small" onClick={() => setShowDaysTable(true)}>
            טבלת ימי חופשה ▾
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
            title="סה״כ ימים (אחרי התיישנות)"
            value={vacation.claimable_total_days ?? vacation.grand_total_days}
            formatter={numberFormatter(2)}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title={deducting ? 'שווי לפני התיישנות (אחרי ניכוי ימים)' : 'שווי לפני התיישנות'}
            value={deducting ? (vacation.grand_total_net_value ?? vacation.grand_total_value) : vacation.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="שווי אחרי התיישנות"
            value={limitation?.claimable_amount ?? vacation.grand_total_value}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-ok)' }}
          />
        </Col>
      </Row>

      {expiredYears.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredYears.map(y => y.year))}
          amount={screen.expired_total}
        >
          {yearTable(expiredYears)}
        </ExpiredDrawer>
      )}
      {(activeYears.length > 0 || expiredYears.length === 0) && yearTable(activeYears)}
      <PartialNotes
        windowStart={vacationWindow?.effective_window_start}
        rows={activeYears.filter(isYearPartiallyClaimable).map(y => ({
          label: `שנת ${y.year}`,
          claimed: y.claimable_value ?? (deducting ? (y.net_value ?? y.year_value) : y.year_value),
          full: deducting ? (y.net_value ?? y.year_value) : y.year_value,
          fraction: y.claimable_fraction,
        }))}
      />

      {/* ניכוי ימי חופשה שנוצלו — אופציונלי. key: reset the draft whenever the saved input changes */}
      {onApplyUsedDays && (
        <VacationUsedDaysPanel
          key={JSON.stringify(usedDays || {})}
          vacation={vacation}
          usedDays={usedDays || {}}
          appliedUsedDays={appliedUsedDays}
          onApply={onApplyUsedDays}
          recalculating={recalculating}
        />
      )}

      {/* פאנל התיישנות חופשה */}
      {/* Filed more than three years after the employment ended: the window starts after it (pipeline.py) */}
      {limitation && vacationWindow && (
        <div style={{
          marginTop: 16, padding: '16px',
          background: 'rgba(154, 123, 47,0.06)',
          borderRadius: 8, border: '1px solid rgba(154, 123, 47,0.2)',
        }}>
          <Text strong style={{ color: 'var(--c-text-2)', display: 'block', marginBottom: 12, fontSize: 16 }}>
            התיישנות חופשה: שלוש השנים הקלנדריות שלפני שנת סיום העבודה, ושנת הסיום עצמה
          </Text>

          {/* שורת מידע ראשית */}
          <Row gutter={[16, 8]} style={{ marginBottom: 12 }}>
            <Col span={12}>
              <div style={{ padding: '8px 12px', background: 'var(--c-surface)', borderRadius: 6, border: '1px solid var(--c-border)' }}>
                <Text type="secondary" style={{ fontSize: 12, display: 'block' }}>סיום העבודה</Text>
                <Text strong className="ltr-number" style={{ fontSize: 14 }}>
                  {employmentEnd ? formatDate(employmentEnd) : '—'}
                </Text>
              </div>
            </Col>
            <Col span={12}>
              <div style={{ padding: '8px 12px', background: 'rgba(154, 123, 47,0.1)', borderRadius: 6, border: '1px solid rgba(154, 123, 47,0.3)' }}>
                {vacationLapsed ? (
                  <Text strong style={{ fontSize: 14, color: 'var(--c-danger)', display: 'block' }}>
                    התביעה לחופשה התיישנה, כי הוגשה יותר משלוש שנים לאחר סיום העבודה.
                  </Text>
                ) : (<>
                <Text type="secondary" style={{ fontSize: 12, display: 'block' }}>ניתן לתבוע חופשה החל מתאריך:</Text>
                <Text strong className="ltr-number" style={{ fontSize: 16, color: 'var(--c-accent)' }}>
                  {formatDate(vacationWindow.effective_window_start)}
                </Text>
                </>)}
                {!vacationLapsed && vacationWindow.base_window_start !== vacationWindow.effective_window_start && (
                  <Text type="secondary" style={{ fontSize: 12, display: 'block' }}>
                    בלי הקפאת ההתיישנות היה התאריך {formatDate(vacationWindow.base_window_start)}. ההקפאה הקדימה אותו.
                  </Text>
                )}
              </div>
            </Col>
          </Row>

          {/* מספרים */}
          <Row gutter={16}>
            <Col span={6}>
              <Statistic
                title="תקופת התביעה"
                value={formatDurationDisplay(limitation.claimable_duration?.display) || '—'}
                valueStyle={{ color: 'var(--c-accent)', fontSize: 14 }}
              />
            </Col>
            <Col span={6}>
              <Statistic
                title="שנים שהתיישנו"
                value={vacation.years.filter(y => (y.claimable_fraction ?? 1) === 0).length}
                formatter={(val) => (
                  <span dir="rtl" style={{ unicodeBidi: 'isolate' }}>
                    {val} מתוך {vacation.years.length}
                  </span>
                )}
                valueStyle={{ fontSize: 14 }}
              />
            </Col>
            <Col span={6}>
              <Statistic
                title="שווי שהתיישן"
                value={limitation.excluded_amount ?? 0}
                formatter={moneyFormatter}
                suffix="₪"
                valueStyle={{ color: 'var(--c-danger)', fontSize: 14 }}
              />
            </Col>
            <Col span={6}>
              <Statistic
                title="שווי לתביעה"
                value={limitation.claimable_amount ?? vacation.grand_total_value}
                formatter={moneyFormatter}
                suffix="₪"
                valueStyle={{ color: 'var(--c-ok)', fontSize: 14 }}
              />
            </Col>
          </Row>
        </div>
      )}
    </Card>

    <Modal
      title={`טבלת ימי חופשה — ${industryLabels[vacation.industry] || vacation.industry}`}
      open={showDaysTable}
      onCancel={() => setShowDaysTable(false)}
      footer={null}
      width={500}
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
            title: 'שבוע 5 ימים',
            dataIndex: 'five_day',
            key: 'five_day',
          },
          {
            title: 'שבוע 6 ימים',
            dataIndex: 'six_day',
            key: 'six_day',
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
      {vacation.industry === 'construction' && has55Plus && (
        <>
          <Divider />
          <Text strong style={{ display: 'block', marginBottom: 8 }}>
            טבלת גיל 55+ (ותק 11 ומעלה)
          </Text>
          <Table
            dataSource={VACATION_DAYS_TABLES.construction_55plus.map((row, i) => ({ ...row, key: i }))}
            columns={[
              { title: 'ותק (שנים שלמות)', dataIndex: 'range', key: 'range', render: (v: string) => <span dir="ltr" style={{ unicodeBidi: 'isolate' }}>{v}</span> },
              { title: 'שבוע 5 ימים', dataIndex: 'five_day', key: 'five_day' },
              { title: 'שבוע 6 ימים', dataIndex: 'six_day', key: 'six_day' },
            ]}
            pagination={false}
            size="small"
            rowClassName={(row) => {
              const sen = vacation.years.find(y => y.is_55_plus || y.age_55_split)?.seniority_years ?? 0;
              return seniorityInRange(sen, row.range) ? 'highlighted-row' : '';
            }}
          />
          <Text type="secondary" style={{ fontSize: 12, marginTop: 4, display: 'block' }}>
            * הטבלה חלה על עובדי בנייה שהגיעו לגיל 55 ויש להם ותק ענפי של 11 שנים ומעלה.
          </Text>
        </>
      )}
    </Modal>
    </>
  );
};
