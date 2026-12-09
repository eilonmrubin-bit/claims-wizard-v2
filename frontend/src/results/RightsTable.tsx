import {
  Card,
  Table,
  Space,
  Tooltip,
} from 'antd';
import {
  CalendarOutlined,
} from '@ant-design/icons';
import type { ClaimSummaryRight, DeductionResult } from './types';
import { formatCurrency } from './format';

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

const translateRightName = (name: string): string => {
  return rightNameTranslations[name] || name;
};

export const RightsTable: React.FC<{
  rights: ClaimSummaryRight[];
  deductionResults?: Record<string, DeductionResult>;
}> = ({ rights, deductionResults }) => {
  const columns = [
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
        <span className="ltr-number" style={{ color: v > 0 ? 'var(--c-danger)' : 'var(--c-text)' }}>
          {v > 0 ? `-${formatCurrency(v)}` : '-'}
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
              <span className="ltr-number" style={{ color: 'var(--c-danger)' }}>-{formatCurrency(record.after_limitation)}</span>
            </Tooltip>
          );
        }
        return <span className="ltr-number" style={{ color: 'var(--c-danger)' }}>-{formatCurrency(v)}</span>;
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
        dataSource={rights}
        columns={columns}
        rowKey="right_id"
        pagination={false}
        size="small"
        rowClassName={(record) => (!record.show ? 'dimmed-row' : '')}
      />
    </Card>
  );
};
