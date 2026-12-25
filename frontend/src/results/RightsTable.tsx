import { Card, Space, Tooltip } from 'antd';
import { sortByRightsOrder } from './rightsOrder';
import { ResultTable as Table } from './ResultTable';
import {
  CalendarOutlined,
} from '@ant-design/icons';
import type { ClaimSummaryRight, DeductionResult } from './types';
import { formatCurrency } from './format';
import { scrollBehavior } from '../guide/anchors';
import { usePreferences } from '../preferences';

// ============================================================================
// ב. RightsTable - טבלת פירוט זכויות
// ============================================================================

// Translation map for right names (English IDs to Hebrew)
const rightNameTranslations: Record<string, string> = {
  'training_fund': 'קרן השתלמות',
  'pension': 'פנסיה',
  'vacation': 'חופשה שנתית',
  'recreation': 'דמי הבראה',
  'holidays': 'דמי חגים',
  'overtime': 'שעות נוספות',
  'severance': 'פיצויי פיטורים',
  'prior_notice': 'דמי הודעה מוקדמת',
  'convalescence': 'דמי הבראה',
};

/** The right's detailed section on the results screen (ResultsView: id="right-<right_id>"), if shown */
const SECTION_RIGHTS = new Set(['overtime', 'holidays', 'severance', 'recreation', 'pension', 'training_fund', 'travel', 'meal_allowance', 'vacation',
  'daily_meals', 'travel_time', 'shift_supplement', 'seniority_bonus', 'annual_grant', 'meal_money', 'family_allowance']);
const sectionOf = (rightId: string) => document.getElementById(`right-${rightId}`);

const translateRightName = (name: string): string => {
  return rightNameTranslations[name] || name;
};

export const RightsTable: React.FC<{
  rights: ClaimSummaryRight[];
  deductionResults?: Record<string, DeductionResult>;
  /** Rights that are not due, with the calculation's reason */
  notDue?: { name: string; reason: string }[];
}> = ({ rights, deductionResults, notDue = [] }) => {
  // Columns that would only repeat a number or show "-" are left out (user rule: no irrelevant columns)
  const hasLimitation = rights.some((r) => r.limitation_excluded > 0.005);
  const hasDeduction = rights.some((r) => deductionResults?.[r.right_id]?.show_deduction && r.deduction_amount !== 0);
  const showAll = usePreferences().prefs.show_empty_columns;
  const hidden = new Set<string>(showAll ? [] : [
    ...(hasLimitation ? [] : ['limitation_excluded', 'after_limitation']),
    ...(hasDeduction ? [] : ['deduction_amount']),
    ...(!hasLimitation && !hasDeduction ? ['full_amount'] : []),
    ...(hasLimitation && !hasDeduction ? ['after_limitation'] : []),
  ]);
  const allColumns = [
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>זכות</span>,
      dataIndex: 'name',
      key: 'name',
      render: (v: string) => <span style={{ color: 'var(--c-text)' }}>{translateRightName(v)}</span>,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>סכום מלא</span>,
      dataIndex: 'full_amount',
      key: 'full_amount',
      render: (v: number) => <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatCurrency(v)}</span>,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>התיישנות</span>,
      dataIndex: 'limitation_excluded',
      key: 'limitation_excluded',
      render: (v: number) => (
        <span className="ltr-number" style={{ color: v >= 0.005 ? 'var(--c-danger)' : 'var(--c-text)' }}>
          {v >= 0.005 ? formatCurrency(-v) : '-'}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>אחרי התיישנות</span>,
      dataIndex: 'after_limitation',
      key: 'after_limitation',
      render: (v: number) => <span className="ltr-number" style={{ color: 'var(--c-text)' }}>{formatCurrency(v)}</span>,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>ניכוי מעסיק</span>,
      dataIndex: 'deduction_amount',
      key: 'deduction_amount',
      render: (v: number, record: ClaimSummaryRight) => {
        const deduction = deductionResults?.[record.right_id];
        if (!deduction?.show_deduction || v === 0) return <span style={{ color: 'var(--c-text)' }}>-</span>;
        // Deduction ≥ the right: only the right's amount is deducted (net = 0), not the amount entered
        if (deduction.warning) {
          return (
            <Tooltip title={<>סכום שהוזן: <span className="ltr-number">{formatCurrency(v)}</span></>}>
              <span className="ltr-number" style={{ color: 'var(--c-danger)' }}>{formatCurrency(-record.after_limitation)}</span>
            </Tooltip>
          );
        }
        return <span className="ltr-number" style={{ color: 'var(--c-danger)' }}>{formatCurrency(-v)}</span>;
      },
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>לתביעה</span>,
      dataIndex: 'after_deductions',
      key: 'after_deductions',
      render: (v: number) => (
        <span className="ltr-number" style={{ fontWeight: 'bold', color: 'var(--c-accent)' }}>
          {formatCurrency(v)}
        </span>
      ),
    },
  ];
  const columns = allColumns.filter((c) => !hidden.has(c.key));

  return (
    <Card
      title={
        <Space>
          <CalendarOutlined />
          <span>פירוט זכויות</span>
        </Space>
      }
      className="results-card"
    >
      <Table
        dataSource={sortByRightsOrder(rights, r => r.right_id)}
        columns={columns}
        rowKey="right_id"
        pagination={false}
        size="small"
        rowClassName={(record) => [!record.show && 'dimmed-row', SECTION_RIGHTS.has(record.right_id) && 'rights-row-link'].filter(Boolean).join(' ')}
        onRow={(record) => {
          if (!SECTION_RIGHTS.has(record.right_id)) return {};
          const go = () => sectionOf(record.right_id)?.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
          return {
            onClick: go,
            tabIndex: 0,
            // The row keeps its table role (the amounts are read as a table); the hint says what Enter does
            'aria-description': 'Enter עובר לפירוט הזכות',
            onKeyDown: (e: React.KeyboardEvent) => {
              if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return;
              e.preventDefault();
              go();
            },
          };
        }}
      />
      {notDue.length > 0 && (
        <ul className="rights-not-due">
          {notDue.map((r) => <li key={r.name}><b>{r.name}</b>: {r.reason}</li>)}
        </ul>
      )}
    </Card>
  );
};
