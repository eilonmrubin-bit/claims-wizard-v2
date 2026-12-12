import { Alert, Card, Space, Tag, Typography } from 'antd';
import { SwapOutlined } from '@ant-design/icons';
import { ResultTable as Table } from './ResultTable';
import type { ClaimSummary, NetAsGrossAlternative, OvertimeAlternativeResult } from './types';
import { formatCurrency } from './format';
import { ExcelExportButton } from './ExcelExportButton';
import { OvertimeAlternativesTab } from './overtime/OvertimeAlternativesTab';
import { HelpTip } from '../components/Help';
import { fieldHelp } from '../helpTexts';

// תחשיבים חלופיים — לעולם לא בתביעה. בלי "משא ומתן" בשום מקום: ייתכן שיוצגו לשופט או לצדדים (המשתמש, 13.12.2026).
// ראשון: נטו כברוטו (salary-conversion/SKILL.md), אחריו חלופות השעות הנוספות (overtime-calculation/SKILL.md).

const ltr = (text: string) => <span dir="ltr" style={{ display: 'inline-block', whiteSpace: 'nowrap' }}>{text}</span>;

interface NetRow {
  key: string;
  name: string;
  legal: number;
  alternative: number;
  total?: boolean;
}

const NetAsGrossTable: React.FC<{ alt: NetAsGrossAlternative }> = ({ alt }) => {
  const rows: NetRow[] = [
    ...alt.per_right.map((r) => ({ key: r.right_id, name: r.name, legal: Number(r.legal), alternative: Number(r.alternative) })),
    { key: 'total', name: 'סך התביעה', legal: Number(alt.total_legal), alternative: Number(alt.total_alternative), total: true },
  ];
  const money = (v: number, r: NetRow) => <Typography.Text strong={r.total}>{ltr(formatCurrency(v))}</Typography.Text>;
  return (
    <Table<NetRow>
      dataSource={rows}
      pagination={false}
      size="middle"
      rowClassName={(r) => (r.total ? 'alt-legal-row' : '')}
      columns={[
        { title: 'רכיב', dataIndex: 'name', render: (v: string, r: NetRow) => <Typography.Text strong={r.total}>{v}</Typography.Text> },
        { title: 'בכתב התביעה', dataIndex: 'legal', align: 'left', render: money },
        { title: 'נטו כברוטו', dataIndex: 'alternative', align: 'left', render: money },
        { title: 'הפרש', key: 'diff', align: 'left', render: (_: unknown, r: NetRow) => money(r.alternative - r.legal, r) },
      ]}
    />
  );
};

export const AlternativesCard: React.FC<{
  netAsGross: NetAsGrossAlternative | null;
  overtimeAlternatives: OvertimeAlternativeResult[];
  summary?: ClaimSummary;
  ssot?: { input?: object } & object;
  caseId?: string | null;
}> = ({ netAsGross, overtimeAlternatives, summary, ssot, caseId }) => (
  <Card
    className="results-card"
    title={
      <Space>
        <SwapOutlined />
        <span>תחשיבים חלופיים</span>
        <Tag>לא לכתב התביעה</Tag>
      </Space>
    }
  >
    <Alert
      type="warning"
      showIcon
      style={{ marginBottom: 16 }}
      message="לא לכתב התביעה"
      description="תחשיבים אלה אינם נכללים בסיכום התביעה, בכתב התביעה או בנספח החישובים."
    />
    <Typography.Title level={5}>
      <Space size={4}>
        <span>נטו כברוטו</span>
        <HelpTip help={fieldHelp.netAsGross} />
      </Space>
    </Typography.Title>
    {netAsGross ? (
      <>
        <Typography.Paragraph type="secondary">
          בתביעה שכר שהוזן כנטו הוגדל ב-12% כדי להגיע לברוטו. כאן אותו סכום נחשב כברוטו, בלי התוספת, וכל הרכיבים חושבו מחדש.
        </Typography.Paragraph>
        <NetAsGrossTable alt={netAsGross} />
      </>
    ) : (
      <Typography.Paragraph type="secondary">לא רלוונטי: כל השכר הוזן כברוטו.</Typography.Paragraph>
    )}
    {overtimeAlternatives.length > 0 && (
      <>
        <Typography.Title level={5} style={{ marginTop: 24 }}>שעות נוספות</Typography.Title>
        <OvertimeAlternativesTab alternatives={overtimeAlternatives} summary={summary} />
      </>
    )}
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
  </Card>
);
