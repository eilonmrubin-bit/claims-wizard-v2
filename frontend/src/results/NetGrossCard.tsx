import { Alert, Card, Space, Typography } from 'antd';
import { LegalSourceTip } from '../legal/LegalSourceTip';
import { BackgroundLink } from '../legal/background/BackgroundLink';
import { CalculatorOutlined } from '@ant-design/icons';
import { ResultTable as Table } from './ResultTable';
import type { PeriodMonthRecord } from './types';
import { formatCurrency } from './format';
import { detailLines, grossUpRows, spanText, type GrossUpRow } from './netGross';

const { Text, Paragraph } = Typography;

const RESIDENCY: Record<string, string> = { resident: 'תושב ישראל', non_resident: 'תושב חוץ', area: 'תושב שטחים שעבד בהתנחלות' };
const MARITAL: Record<string, string> = { single: 'רווק', married: 'נשוי', divorced: 'גרוש', widowed: 'אלמן' };
const UNIT: Record<string, string> = { daily: 'ליום', hourly: 'לשעה', monthly: 'לחודש', per_shift: 'למשמרת' };

/**
 * "גילום נטו לברוטו" (user, 13.12.2026): shown only when a net wage was entered. For every
 * period in which the wage and the tax data did not change: the net, the gross, each
 * deduction and the reverse check; the full calculation opens under each row.
 */
export const NetGrossCard: React.FC<{
  periodMonthRecords?: PeriodMonthRecord[];
  windowStart?: string;
  personal?: { marital_status?: string | null };
}> = ({ periodMonthRecords, windowStart, personal }) => {
  const rows = grossUpRows(periodMonthRecords, windowStart);
  if (rows.length === 0) return null;
  const g0 = rows[0].g;
  // Points can change by tax year (worker type in the helper table, 16.12.2026)
  const pts = Array.from(new Set(rows.map((r) => r.g.credit_points)));
  const pointsText = pts.length > 1 ? 'לפי שנת המס, כמפורט בכל שורה' : (pts[0] || 'אין');
  const marital = MARITAL[personal?.marital_status ?? ''] ?? 'לא צוין';
  const col = (title: string, get: (r: GrossUpRow) => number, strong = false) => ({
    title,
    key: title,
    render: (_: unknown, r: GrossUpRow) => (
      <span className="ltr-number" style={strong ? { color: 'var(--c-accent)', fontWeight: 'bold' } : undefined}>
        {formatCurrency(get(r))}
      </span>
    ),
  });
  const columns = [
    { title: 'תקופה', key: 'period', render: (_: unknown, r: GrossUpRow) => `${spanText(r)} (${r.g.tax_year})` },
    col('נטו', (r) => r.net),
    col('ברוטו', (r) => r.gross, true),
    col('מס הכנסה', (r) => r.g.income_tax),
    col('ביטוח לאומי', (r) => r.g.national_insurance),
    col('ביטוח בריאות', (r) => r.g.health),
    col('פנסיה (עובד)', (r) => r.g.employee_pension),
    {
      title: 'השכר שהוזן, בברוטו',
      key: 'unit',
      render: (_: unknown, r: GrossUpRow) => (
        <span className="ltr-number">{formatCurrency(r.inputAmount * r.ratio)} {UNIT[r.inputType] ?? ''}</span>
      ),
    },
  ];
  return (
    <Card
      title={<Space><CalculatorOutlined /><span>גילום נטו לברוטו</span><LegalSourceTip topic="net_gross" /></Space>}
      extra={<BackgroundLink topic="net_gross" />}
      className="results-card"
    >
      <Paragraph style={{ color: 'var(--c-text)' }}>
        השכר ברוטו בכל תקופה הוא השכר שממנו, אחרי מס הכנסה, ביטוח לאומי וביטוח בריאות (ובתלושים פיקטיביים גם חלק העובד בפנסיה), נותר
        בדיוק הנטו ששולם. המס מחושב לפי תקנה 3(א) ותוספת א' לתקנות מס הכנסה (ניכוי ממשכורת): השכר החודשי כפול 12, מדרגות
        המס של השנה, פחות נקודות הזיכוי, חלקי 12. אין מקדם קבוע: לכל תקופה בה השתנו השכר או נתוני המס יש שורה
        משלה, ובפתיחת השורה מופיע התחשיב המלא.
      </Paragraph>
      <Paragraph style={{ color: 'var(--c-text)' }}>
        <Text type="secondary">נתוני העובד: </Text>
        {RESIDENCY[g0.residency]}; מצב משפחתי: {marital}; נקודות זיכוי: {pointsText}; הכנסות נוספות: אין.
        <br />
        <Text type="secondary">הנחות: </Text>
        חלק העובד בפנסיה נכלל בשכר; הטבות ורכיבים שאינם שכר אינם נכללים; הפרשות המעסיק אינן חלק מהברוטו.
      </Paragraph>
      <Table
        dataSource={rows}
        columns={columns}
        rowKey={(r) => `${r.first[0]}-${r.first[1]}-${r.inputAmount}`}
        pagination={false}
        size="small"
        expandable={{
          expandedRowRender: (r) => (
            <ol style={{ margin: 0, paddingInlineStart: 20, lineHeight: 1.9 }}>
              {detailLines(r).map((s) => <li key={s}>{s}</li>)}
            </ol>
          ),
          columnTitle: <span style={{ color: 'var(--c-text-2)', whiteSpace: 'nowrap' }}>תחשיב</span>,
        }}
      />
      <Alert
        type="info"
        showIcon
        style={{ marginTop: 12 }}
        message="התחשיב נכנס לכתב התביעה ולנספח החישובים. בתביעה בסכום משמעותי או בגילום מורכב, ראיה חזקה יותר היא תחשיב או חוות דעת של מומחה לחישובי שכר ומיסוי שכר."
      />
    </Card>
  );
};
