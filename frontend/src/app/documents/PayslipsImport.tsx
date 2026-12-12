/** Payslips: one row per month (typed now; read from files later), split into salary tiers */
import { useState } from 'react';
import { Alert, Button, DatePicker, Input, Popconfirm, Select, Table } from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { HelpTip } from '../../components/Help';
import { formatDate } from '../../results/format';
import { applyPayslipTiers } from './applyProposal';
import { deriveTiers } from './documentsApi';
import type { PayslipResult, PayslipRowInput, RateType } from './documentTypes';
import type { UpdateFieldProps } from './props';

const RATE_OPTIONS: { value: RateType; label: string }[] = [
  { value: 'hourly', label: 'שעתי' }, { value: 'daily', label: 'יומי' }, { value: 'monthly', label: 'חודשי' },
];
const RATE_LABEL: Record<string, string> = { hourly: 'לשעה', daily: 'ליום', monthly: 'לחודש' };

let rowSeq = 0;
const newKey = () => `ps-${Date.now()}-${rowSeq++}`;

export default function PayslipsImport({ formData, updateField }: UpdateFieldProps) {
  const rows = formData.documents?.payslips ?? [];
  const [result, setResult] = useState<PayslipResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [applied, setApplied] = useState<string | null>(null);

  const setRows = (next: PayslipRowInput[]) => {
    updateField('documents', { ...formData.documents, payslips: next });
    setResult(null);
    setApplied(null);
  };
  const update = (i: number, patch: Partial<PayslipRowInput>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const addRow = () => {
    const last = rows[rows.length - 1];
    const month = last?.month ? dayjs(`${last.month}-01`).add(1, 'month').format('YYYY-MM') : '';
    setRows([...rows, { key: newKey(), month, rate_type: last?.rate_type ?? 'hourly', rate: last?.rate ?? '' }]);
  };

  const derive = async () => {
    setError(null);
    try {
      setResult(await deriveTiers(rows));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const apply = () => {
    if (!result) return;
    const { patch, blocked } = applyPayslipTiers(formData, result.tiers.map((t) => t.tier));
    if (blocked || !patch?.salary_tiers) {
      setError(blocked ?? null);
      return;
    }
    updateField('salary_tiers', patch.salary_tiers);
    setApplied(`${result.tiers.length} מדרגות שכר נכנסו לטופס.`);
  };

  return (
    <div>
      <p style={{ color: 'var(--c-text-2)' }}>
        בשלב זה מקלידים את התעריף מכל תלוש. קריאה אוטומטית של תלושים מקובץ תתווסף בהמשך.
      </p>
      <Table
        size="small"
        rowKey="key"
        dataSource={rows}
        pagination={false}
        locale={{ emptyText: 'עדיין לא הוזנו תלושים.' }}
        columns={[
          {
            title: 'חודש', key: 'month', width: 150,
            render: (_, r, i) => (
              <DatePicker picker="month" format="MM.YYYY" value={r.month ? dayjs(`${r.month}-01`) : null}
                onChange={(d) => update(i, { month: d ? d.format('YYYY-MM') : '' })} placeholder="חודש" />
            ),
          },
          {
            title: 'סוג שכר', key: 'type', width: 120,
            render: (_, r, i) => <Select value={r.rate_type} options={RATE_OPTIONS} onChange={(v) => update(i, { rate_type: v })} style={{ width: '100%' }} />,
          },
          {
            title: 'תעריף בתלוש (₪)', key: 'rate', width: 150,
            render: (_, r, i) => <Input dir="ltr" value={r.rate} onChange={(e) => update(i, { rate: e.target.value.replace(/[^\d.]/g, '') })} />,
          },
          {
            title: 'ברוטו (רשות)', key: 'gross', width: 150,
            render: (_, r, i) => <Input dir="ltr" value={r.gross_total ?? ''} onChange={(e) => update(i, { gross_total: e.target.value.replace(/[^\d.]/g, '') })} />,
          },
          {
            key: 'del', width: 48,
            render: (_, _r, i) => <Button type="text" icon={<DeleteOutlined />} aria-label="מחיקת שורה" onClick={() => setRows(rows.filter((_x, j) => j !== i))} />,
          },
        ]}
      />
      <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
        <Button icon={<PlusOutlined />} onClick={addRow}>הוסף חודש</Button>
        <Button onClick={derive} disabled={!rows.some((r) => r.month && r.rate)}>חלק למדרגות שכר</Button>
      </div>

      {error && <Alert type="warning" showIcon message={error} style={{ marginTop: 12 }} />}
      {applied && <Alert type="success" showIcon message={applied} style={{ marginTop: 12 }} />}

      {result && (
        <div style={{ marginTop: 16 }}>
          {result.issues.length > 0 && (
            <Alert type="warning" showIcon style={{ marginBottom: 12 }} message="שורות שלא נכללו:"
              description={<ul style={{ margin: 0 }}>{result.issues.map((m) => <li key={m}>{m}</li>)}</ul>} />
          )}
          {result.missing_months.length > 0 && (
            <p style={{ color: 'var(--c-danger)' }}>
              <b>אין תלוש לחודשים: {result.missing_months.map((m) => `${m.slice(5)}.${m.slice(0, 4)}`).join(', ')}.</b> לחודשים האלה יש להזין מדרגת שכר ידנית.
            </p>
          )}
          <ol>
            {result.tiers.map((t) => (
              <li key={t.tier.id}>
                <span dir="ltr">{formatDate(t.tier.start)}–{formatDate(t.tier.end)}</span>
                {': '}{Number(t.tier.amount).toLocaleString('he-IL')} ₪ {RATE_LABEL[t.tier.type]}, ברוטו
                <HelpTip help={{ title: 'מקור המדרגה', body: t.explain, guide: 'documents-payslips' }} />
              </li>
            ))}
          </ol>
          <Popconfirm
            title="החלה על הטופס"
            description="המדרגות ייכנסו למדרגות השכר בטופס. מדרגות שנוצרו קודם מתלושים יוחלפו."
            okText="החל" cancelText="ביטול" onConfirm={apply}
          >
            <Button type="primary">החל על הטופס</Button>
          </Popconfirm>
        </div>
      )}
    </div>
  );
}
