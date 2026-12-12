/** Attendance report (Excel / CSV): read, check against the source, see averages, apply to the form */
import { useRef, useState } from 'react';
import { Alert, Button, Popconfirm, Segmented, Space } from 'antd';
import { FileExcelOutlined } from '@ant-design/icons';
import type { SSOTInput, UpdateFieldProps } from './props';
import { formatDate } from '../../results/format';
import { applyAttendance } from './applyProposal';
import { readAttendance } from './documentsApi';
import type { AttendanceResult } from './documentTypes';
import DaysTable from './DaysTable';
import StatsTable from './StatsTable';
import type { StatsView } from './StatsTable';

const _norm = (t?: string) => (t ?? '').replace(/["'״\s]/g, '');

const COLUMN_NAMES: Record<string, string> = {
  date: 'תאריך', in: 'כניסה', out: 'יציאה', break: 'הפסקה', total: 'סה"כ שעות',
};

export default function AttendanceImport({ formData, updateField }: UpdateFieldProps) {
  const [result, setResult] = useState<AttendanceResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<StatsView>('months');
  const [showDays, setShowDays] = useState(false);
  const [applied, setApplied] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const onFile = async (file: File) => {
    setLoading(true);
    setError(null);
    setApplied(null);
    try {
      const r = await readAttendance(file, formData.rest_day);
      setResult(r);
      setError(r.error);
    } catch (e) {
      setResult(null);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const apply = () => {
    if (!result?.proposal) return;
    const { patch, blocked } = applyAttendance(
      formData as SSOTInput, result.file_name, result.proposal.work_patterns, result.proposal.employment_period);
    if (blocked || !patch) {
      setError(blocked ?? null);
      return;
    }
    if (patch.employment_periods) updateField('employment_periods', patch.employment_periods);
    if (patch.work_patterns) updateField('work_patterns', patch.work_patterns);
    setApplied(`${result.days?.length ?? 0} ימים מתועדים נכנסו לדפוסי העבודה.`
      + (patch.employment_periods ? ' נוספה גם תקופת העסקה לפי הדוח.' : ''));
  };

  const s = result?.summary;
  const rows = s ? (view === 'months' ? s.months : view === 'years' ? s.years : s.segments) : [];

  return (
    <div>
      <input
        ref={fileInput}
        type="file"
        accept=".xlsx,.xlsm,.csv"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = '';
          if (f) onFile(f);
        }}
      />
      <Button icon={<FileExcelOutlined />} loading={loading} onClick={() => fileInput.current?.click()}>
        בחירת דוח נוכחות (אקסל או CSV)
      </Button>

      {error && <Alert type="warning" showIcon message={error} style={{ marginTop: 12 }} />}
      {applied && <Alert type="success" showIcon message={applied} style={{ marginTop: 12 }} />}

      {result && s && (
        <div style={{ marginTop: 16 }}>
          <p>
            נקרא הקובץ <b>{result.file_name}</b>
            {result.sheet && <>, גיליון <b>{result.sheet}</b></>}, שורת כותרת {result.header_row}.
            {' '}העמודות שנקראו: {Object.entries(result.columns ?? {}).map(([k, v]) => (_norm(v) === _norm(COLUMN_NAMES[k]) ? `"${v}"` : `"${v}" (${COLUMN_NAMES[k] ?? k})`)).join(', ')}.
          </p>
          <p>
            הדוח מכסה את התקופה <span dir="ltr">{formatDate(s.first_day)}–{formatDate(s.last_day)}</span>,
            {' '}ותועדו בו {result.days?.length} ימי עבודה.
            {s.missing_months.length > 0 && (
              <b style={{ color: 'var(--c-danger)' }}> אין בדוח אף יום בחודשים: {s.missing_months.map((m) => `${m.slice(5)}.${m.slice(0, 4)}`).join(', ')}. לחודשים האלה יש להזין דפוס עבודה ידנית.</b>
            )}
          </p>

          {(result.issues?.length ?? 0) > 0 && (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 12 }}
              message={result.issues!.length === 1
                ? 'שורה אחת לא נקלטה. יש לבדוק אותה מול הדוח המקורי:'
                : `${result.issues!.length} שורות לא נקלטו. יש לבדוק אותן מול הדוח המקורי:`}
              description={<ul style={{ margin: 0 }}>{result.issues!.map((i) => <li key={`${i.row}-${i.message}`}>שורה {i.row}: {i.message}</li>)}</ul>}
            />
          )}

          <Space style={{ marginBottom: 8 }}>
            <Segmented<StatsView>
              value={view}
              onChange={setView}
              options={[{ value: 'months', label: 'לפי חודש' }, { value: 'segments', label: 'לפי תקופה מתועדת' }, { value: 'years', label: 'לפי שנה' }]}
            />
            <Button type="link" onClick={() => setShowDays((v) => !v)}>{showDays ? 'הסתר את הימים שנקראו' : 'הצג את הימים שנקראו'}</Button>
          </Space>
          {showDays ? <DaysTable days={result.days ?? []} /> : <StatsTable rows={rows} missing={s.missing_months} view={view} />}

          <div style={{ marginTop: 16 }}>
            <Popconfirm
              title="החלה על הטופס"
              description={(
                <div style={{ maxWidth: 360 }}>
                  כל יום שבדוח ייכנס לחישוב בשעות שתועדו בו. ימים שאינם בדוח ייחשבו ימים שלא עבד בהם.
                  {formData.employment_periods.some((p) => p.start && p.end) ? '' : ' תתווסף תקופת העסקה מהיום הראשון בדוח עד האחרון.'}
                </div>
              )}
              okText="החל"
              cancelText="ביטול"
              onConfirm={apply}
            >
              <Button type="primary">החל על הטופס</Button>
            </Popconfirm>
          </div>
        </div>
      )}
    </div>
  );
}
