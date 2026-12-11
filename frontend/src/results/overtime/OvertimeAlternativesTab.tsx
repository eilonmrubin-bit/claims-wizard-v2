import { Alert, Typography } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import type { ClaimSummary, OvertimeAlternativeResult } from '../types';
import { formatCurrency } from '../format';
import { ExcelExportButton } from '../ExcelExportButton';

// תחשיבים חלופיים לשעות נוספות — למשא ומתן בלבד (overtime-calculation/SKILL.md)

const hoursFmt = (h: number) => (Number(h) || 0).toLocaleString('he-IL', { maximumFractionDigits: 2 });

function describeAlternative(alt: OvertimeAlternativeResult): string {
  const parts = [
    alt.hourly_basis === 'actual_hours' ? 'ערך שעתי לפי השעות בפועל' : 'ערך שעתי לפי החוק',
    alt.claim_scope === 'premium_only' ? 'תוספות בלבד' : 'בסיס ותוספת לפי החוק',
    alt.monthly_ot_cap == null ? 'כל השעות' : `עד ${hoursFmt(alt.monthly_ot_cap)} שעות נוספות בחודש (תיקון 24)`,
  ];
  return parts.join(' · ');
}

interface Row {
  key: string;
  name: string;
  description: string;
  hours: number;
  amount: number;
  diff: number | null;
  percent: number | null;
  claimTotal: number;
  legal?: boolean;
}

const ltr = (text: string) => <span dir="ltr" style={{ display: 'inline-block', whiteSpace: 'nowrap' }}>{text}</span>;

export const OvertimeAlternativesTab: React.FC<{
  alternatives: OvertimeAlternativeResult[];
  summary?: ClaimSummary;
  ssot?: { input?: object } & object;
  caseId?: string | null;
}> = ({ alternatives, summary, ssot, caseId }) => {
  const otRow = summary?.per_right.find((r) => r.right_id === 'overtime');
  const legalAmount = Number(otRow?.after_deductions ?? 0);
  const claimTotal = Number(summary?.total_after_deductions ?? 0);
  const legalHours = alternatives[0]?.ot_hours_total ?? 0;

  const rows: Row[] = [
    {
      key: 'legal',
      name: 'לפי החוק (בכתב התביעה)',
      description: 'החישוב הנתבע',
      hours: Number(legalHours),
      amount: legalAmount,
      diff: null,
      percent: null,
      claimTotal,
      legal: true,
    },
    ...alternatives.map((alt) => {
      const amount = Number(alt.after_deductions);
      return {
        key: alt.id,
        name: alt.name || 'חלופה',
        description: describeAlternative(alt),
        hours: Number(alt.ot_hours_counted),
        amount,
        diff: amount - legalAmount,
        percent: legalAmount > 0 ? (amount / legalAmount) * 100 : null,
        claimTotal: Number(alt.claim_total_with_alternative),
      };
    }),
  ];

  return (
    <div>
      <Alert
        type="warning"
        showIcon
        style={{ marginBottom: 16 }}
        message="לא לכתב התביעה"
        description="תחשיבים אלה מיועדים למשא ומתן בלבד. הסכום הנתבע בשעות נוספות הוא החישוב לפי החוק, והחלופות אינן נכללות בסיכום התביעה, בכתב התביעה או בנספח החישובים."
      />
      <Table<Row>
        dataSource={rows}
        pagination={false}
        size="middle"
        rowClassName={(r) => (r.legal ? 'alt-legal-row' : '')}
        columns={[
          {
            title: 'תחשיב',
            dataIndex: 'name',
            render: (_: string, r: Row) => (
              <div>
                <Typography.Text strong={r.legal}>{r.name}</Typography.Text>
                <div><Typography.Text type="secondary" style={{ fontSize: '0.9em' }}>{r.description}</Typography.Text></div>
              </div>
            ),
          },
          { title: 'שעות נוספות שנספרו (כל התקופה)', dataIndex: 'hours', align: 'left', render: (v: number) => ltr(hoursFmt(v)) },
          { title: 'סכום שעות נוספות', dataIndex: 'amount', align: 'left', render: (v: number) => ltr(formatCurrency(v)) },
          {
            title: 'הפרש מהחוק',
            dataIndex: 'diff',
            align: 'left',
            render: (v: number | null) => (v == null ? '' : ltr(formatCurrency(v))),
          },
          {
            title: 'מתוך החישוב לפי החוק',
            dataIndex: 'percent',
            align: 'left',
            render: (v: number | null) => (v == null ? '' : `${v.toLocaleString('he-IL', { maximumFractionDigits: 1 })}%`),
          },
          { title: 'סך התביעה', dataIndex: 'claimTotal', align: 'left', render: (v: number) => ltr(formatCurrency(v)) },
        ]}
      />
      <Typography.Paragraph type="secondary" style={{ marginTop: 12 }}>
        הסכומים אחרי התיישנות ואחרי קיזוז שעות נוספות ששולמו, כמו בחישוב לפי החוק. "סך התביעה" הוא סך כל הזכויות אם שעות
        נוספות מחושבות לפי אותה שורה.
      </Typography.Paragraph>
      {ssot != null && (
        <ExcelExportButton
          ssot={ssot}
          caseId={caseId}
          workerName={summary?.employment_summary?.worker_name}
          defendantName={summary?.employment_summary?.defendant_name}
          endpoint="/export/excel/alternatives"
          label="תחשיב חלופי לאקסל"
          filePrefix="תחשיב חלופי"
        />
      )}
    </div>
  );
};
