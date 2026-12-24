import { Card, Typography, Space, Alert } from 'antd';
import { ResultTable as Table } from './ResultTable';
import {
  WarningOutlined,
  DollarOutlined,
} from '@ant-design/icons';
import type { EffectivePeriodData, PeriodMonthRecord } from './types';
import { formatCurrency, translateSalaryType, translateNetGross } from './format';
import { monthClaimStatus } from './limitationStatus';
import { ExpiredDrawer } from './limitation/ExpiredDrawer';
import { monthsRange } from './limitation/expiredRange';
import { SalaryCalcList, SalaryCalcSteps } from './SalaryCalcSteps';
import { LegalSourceTip } from '../legal/LegalSourceTip';
import { BackgroundLink } from '../legal/background/BackgroundLink';

const { Text } = Typography;

/** Rows per page in the salary table */
const SALARY_PAGE_SIZE = 24;

// ============================================================================
// ג. SalaryBreakdown - פירוט שכר (מאוחד)
// ============================================================================

// Helper: short month name
const shortMonthName = (month: number): string => {
  const names = ['', 'ינו', 'פבר', 'מרץ', 'אפר', 'מאי', 'יוני', 'יולי', 'אוג', 'ספט', 'אוק', 'נוב', 'דצמ'];
  return names[month] || '';
};

// Helper: format period range
const formatPeriodRange = (first: [number, number], last: [number, number], count: number): string => {
  const f = `${shortMonthName(first[1])} ${first[0]}`;
  if (first[0] === last[0] && first[1] === last[1]) return f;
  const l = `${shortMonthName(last[1])} ${last[0]}`;
  return `${f} — ${l} (${count} ח׳)`;
};

// Consolidated salary row
interface SalaryPeriodRow {
  periodId: string;
  firstMonth: [number, number];
  lastMonth: [number, number];
  monthCount: number;
  salaryInputAmount: number;
  salaryInputType: string;
  salaryNetOrGross: string;
  salaryGrossAmount: number;
  minimumWageValue: number;
  minimumApplied: boolean;
  minimumSource?: string;
  tariffGrade?: number | null;
  minimumGap: number;
  effectiveAmount: number;
  salaryHourly: number;
  salaryDaily: number;
  salaryMonthly: number;
  /** The first month's record: the calculation steps */
  record: PeriodMonthRecord;
}

// Consolidate records - merge months with identical salary data
const consolidateRecords = (records: PeriodMonthRecord[]): SalaryPeriodRow[] => {
  if (records.length === 0) return [];

  // Sort records by month
  const sorted = [...records].sort((a, b) => {
    if (a.month[0] !== b.month[0]) return a.month[0] - b.month[0];
    return a.month[1] - b.month[1];
  });

  const rows: SalaryPeriodRow[] = [];
  let current: SalaryPeriodRow | null = null;

  for (const rec of sorted) {
    const shouldSplit = !current
      || rec.effective_period_id !== current.periodId
      || rec.salary_input_amount !== current.salaryInputAmount
      || rec.minimum_applied !== current.minimumApplied
      || rec.minimum_source !== current.minimumSource
      || (rec.minimum_applied && rec.minimum_wage_value !== current.minimumWageValue)
      || rec.effective_amount !== current.effectiveAmount
      || rec.salary_hours_basis !== current.record.salary_hours_basis;

    if (shouldSplit) {
      if (current) rows.push(current);
      current = {
        periodId: rec.effective_period_id,
        firstMonth: rec.month as [number, number],
        lastMonth: rec.month as [number, number],
        monthCount: 1,
        salaryInputAmount: rec.salary_input_amount,
        salaryInputType: rec.salary_input_type,
        salaryNetOrGross: rec.salary_input_net_or_gross,
        salaryGrossAmount: rec.salary_gross_amount,
        minimumWageValue: rec.minimum_wage_value,
        minimumApplied: rec.minimum_applied,
        minimumSource: rec.minimum_source,
        tariffGrade: rec.tariff_grade,
        minimumGap: rec.minimum_gap,
        effectiveAmount: rec.effective_amount,
        salaryHourly: rec.salary_hourly,
        salaryDaily: rec.salary_daily,
        salaryMonthly: rec.salary_monthly,
        record: rec,
      };
    } else {
      current!.lastMonth = rec.month as [number, number];
      current!.monthCount++;
    }
  }
  if (current) rows.push(current);
  return rows;
};

/** No day length holds a majority of the pattern days: the daily wage was divided by the pattern average */
const NoRegularDayAlert: React.FC<{ records: PeriodMonthRecord[] }> = ({ records }) =>
  records.some((r) => r.no_regular_day) ? (
    <Alert
      message="אף אורך יום לא חל ברוב ימי הדפוס, ולכן אין יום עבודה רגיל, והשכר השעתי חושב לפי ממוצע הדפוס."
      type="info"
      showIcon
      style={{ marginBottom: 12 }}
    />
  ) : null;

export const SalaryBreakdown: React.FC<{
  effectivePeriods?: EffectivePeriodData[];
  periodMonthRecords?: PeriodMonthRecord[];
  windowStart?: string;
}> = ({ effectivePeriods: _effectivePeriods = [], periodMonthRecords = [], windowStart }) => {
  if (!periodMonthRecords.length) {
    return null;
  }

  // Time-barred months are consolidated separately and shown in the closed grey drawer
  const isExpired = (r: PeriodMonthRecord) => monthClaimStatus(r.month, windowStart) === 'excluded';
  const expiredRecords = periodMonthRecords.filter(isExpired);
  const activeRecords = periodMonthRecords.filter(r => !isExpired(r));
  const expiredRows = consolidateRecords(expiredRecords);
  const consolidatedRows = consolidateRecords(activeRecords.length ? activeRecords : periodMonthRecords);
  const hasAnyMinimumApplied = consolidatedRows.some((r) => r.minimumApplied);

  // Single row - simple card display
  if (consolidatedRows.length === 1 && expiredRows.length === 0) {
    const row = consolidatedRows[0];
    return (
      <Card
        extra={<BackgroundLink topic="salary" />}
        title={
          <Space>
            <DollarOutlined />
            <span>פירוט שכר</span>
            <LegalSourceTip topic="salary" />
          </Space>
        }
        className="results-card"
      >
        <div style={{ padding: '8px 0' }}>
          <NoRegularDayAlert records={periodMonthRecords} />
          <div style={{ marginBottom: 12 }}>
            <Text strong style={{ fontSize: '1.1em', color: 'var(--c-text)' }}>
              {formatPeriodRange(row.firstMonth, row.lastMonth, row.monthCount)}
            </Text>
          </div>
          <div style={{ marginBottom: 8 }}>
            <Text type="secondary">קלט: </Text>
            <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
              {formatCurrency(row.salaryInputAmount)} {translateSalaryType(row.salaryInputType)} {translateNetGross(row.salaryNetOrGross)}
            </span>
          </div>
          {row.minimumApplied && (
            <Alert
              message={row.minimumSource === 'tariff'
                ? `השכר היה נמוך מהשכר התעריפי בענף הבנייה (דרגה ${row.tariffGrade ?? 1}), ולכן החישוב נעשה לפי השכר התעריפי (${formatCurrency(row.minimumWageValue)}).`
                : `השכר היה נמוך משכר המינימום, ולכן החישוב נעשה לפי שכר המינימום (${formatCurrency(row.minimumWageValue)}).`}
              type="warning"
              showIcon
              icon={<WarningOutlined />}
              style={{
                marginBottom: 12,
                background: 'var(--c-danger-bg)',
                borderColor: 'rgba(255, 107, 107, 0.3)',
              }}
            />
          )}
          <div>
            <Text type="secondary">שכר: </Text>
            <span style={{ color: 'var(--c-accent)' }}>
              שעתי <span className="ltr-number">{formatCurrency(row.salaryHourly)}</span>
            </span>
            <span style={{ margin: '0 8px', color: 'var(--c-text-2)' }}>·</span>
            <span style={{ color: 'var(--c-text)' }}>
              יומי <span className="ltr-number">{formatCurrency(row.salaryDaily)}</span>
            </span>
            <span style={{ margin: '0 8px', color: 'var(--c-text-2)' }}>·</span>
            <span style={{ color: 'var(--c-text)' }}>
              חודשי <span className="ltr-number">{formatCurrency(row.salaryMonthly)}</span>
            </span>
          </div>
          <SalaryCalcSteps record={row.record} />
        </div>
      </Card>
    );
  }

  // Multiple rows - table display
  const columns = [
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>תקופה</span>,
      key: 'period',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <span style={{ color: 'var(--c-text)' }}>
          {formatPeriodRange(record.firstMonth, record.lastMonth, record.monthCount)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>קלט</span>,
      key: 'input',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <Space style={{ color: record.minimumApplied ? 'var(--c-danger)' : 'var(--c-text)' }}>
          <span className="ltr-number">{formatCurrency(record.salaryInputAmount)}</span>
          <span>{translateSalaryType(record.salaryInputType)}</span>
          {record.minimumApplied && <WarningOutlined style={{ color: 'var(--c-danger)' }} />}
        </Space>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>מינימום</span>,
      key: 'minimum',
      render: (_: unknown, record: SalaryPeriodRow) => (
        record.minimumApplied
          ? <span className="ltr-number" style={{ color: 'var(--c-danger)' }}>{formatCurrency(record.minimumWageValue)}</span>
          : <Text type="secondary">—</Text>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>אפקטיבי</span>,
      key: 'effective',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <span className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
          {formatCurrency(record.effectiveAmount)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>שעתי</span>,
      key: 'hourly',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {formatCurrency(record.salaryHourly)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>יומי</span>,
      key: 'daily',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {formatCurrency(record.salaryDaily)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חודשי</span>,
      key: 'monthly',
      render: (_: unknown, record: SalaryPeriodRow) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {formatCurrency(record.salaryMonthly)}
        </span>
      ),
    },
  ];

  const salaryTable = (rows: SalaryPeriodRow[]) => (
    <Table
      dataSource={rows}
      columns={columns}
      rowKey={(record) => `${record.periodId}-${record.firstMonth[0]}-${record.firstMonth[1]}`}
      pagination={rows.length > SALARY_PAGE_SIZE ? { pageSize: SALARY_PAGE_SIZE, showSizeChanger: false, size: 'small' } : false}
      size="small"
      expandable={{
        expandedRowRender: (record) => <SalaryCalcList record={record.record} />,
        columnTitle: <span style={{ color: 'var(--c-text-2)', whiteSpace: 'nowrap' }}>חישוב</span>,
      }}
      rowClassName={(record) =>
        record.minimumApplied ? 'minimum-applied-row' : ''
      }
    />
  );

  return (
    <Card
      extra={<BackgroundLink topic="salary" />}
      title={
        <Space>
          <DollarOutlined />
          <span>פירוט שכר</span>
          <LegalSourceTip topic="salary" />
        </Space>
      }
      className="results-card"
    >
      <NoRegularDayAlert records={periodMonthRecords} />
      {hasAnyMinimumApplied && (
        <Alert
          message={periodMonthRecords.some(r => r.minimum_applied && r.minimum_source === 'tariff')
            ? 'בחלק מהתקופה השכר היה נמוך משכר המינימום או מהשכר התעריפי בענף הבנייה, ולכן החישוב נעשה לפיהם.'
            : periodMonthRecords.some(r => r.minimum_applied && r.minimum_source === 'cleaning')
              ? 'בחלק מהתקופה השכר היה נמוך משכר המינימום או משכר המינימום הענפי בענף הניקיון, ולכן החישוב נעשה לפיהם.'
              : 'בחלק מהתקופה השכר היה נמוך משכר המינימום, ולכן החישוב נעשה לפי שכר המינימום.'}
          type="warning"
          showIcon
          icon={<WarningOutlined />}
          style={{
            marginBottom: 16,
            background: 'var(--c-danger-bg)',
            borderColor: 'rgba(255, 107, 107, 0.3)',
          }}
        />
      )}
      {expiredRows.length > 0 && activeRecords.length > 0 && (
        <ExpiredDrawer range={monthsRange([...expiredRecords].map(r => r.month).sort((a, b) => a[0] - b[0] || a[1] - b[1]))}>
          {salaryTable(expiredRows)}
        </ExpiredDrawer>
      )}
      {salaryTable(consolidatedRows)}
    </Card>
  );
};
