/** Averages per month / documented period / year, each with its "?" explanation from the server */
import { Table } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { ReactNode } from 'react';
import { HelpTip } from '../../components/Help';
import { formatDate } from '../../results/format';
import type { StatsRow } from './documentTypes';

const num = (n: number, places = 2) => Number(n.toFixed(places)).toString();

function Avg({ row, field, title, places }: { row: StatsRow; field: keyof StatsRow; title: string; places?: number }) {
  const v = row[field];
  if (typeof v !== 'number') return null;
  return (
    <span className="doc-avg">
      <span dir="ltr" style={{ display: 'inline-block' }}>{num(v, places)}</span>
      {row.explain[field] && <HelpTip help={{ title, body: row.explain[field], guide: 'documents-averages' }} />}
    </span>
  );
}

export type StatsView = 'months' | 'segments' | 'years';

const monthLabel = (m: string) => `${m.slice(5)}.${m.slice(0, 4)}`;

function rowLabel(r: StatsRow, view: StatsView) {
  if (view === 'months') return monthLabel(r.month ?? '');
  if (view === 'years') return r.label;
  return `${formatDate(r.covered_from)}–${formatDate(r.covered_to)}`;
}

type Row = StatsRow & { key: string; missing?: boolean };

export default function StatsTable({ rows, missing, view }: { rows: StatsRow[]; missing: string[]; view: StatsView }) {
  const data: Row[] = rows.map((r) => ({ ...r, key: r.month ?? r.label ?? r.covered_from }));
  if (view === 'months') {
    for (const m of missing) data.push({ ...rows[0], key: m, month: m, missing: true });
    data.sort((a, b) => a.key.localeCompare(b.key));
  }
  const filled = (fn: (r: Row) => ReactNode) => (_: unknown, r: Row) => (r.missing ? null : fn(r));
  const columns: ColumnsType<Row> = [
    {
      title: view === 'months' ? 'חודש' : view === 'years' ? 'שנה' : 'תקופה מתועדת',
      key: 'label',
      render: (_, r) => (r.missing
        ? <span><span dir="ltr">{rowLabel(r, view)}</span> <b style={{ color: 'var(--c-danger)' }}>חסר דוח</b></span>
        : <span dir="ltr" style={{ display: 'inline-block' }}>{rowLabel(r, view)}</span>),
    },
    { title: 'ימי עבודה', key: 'days', align: 'left', render: filled((r) => r.work_days) },
    { title: 'שעות נטו', key: 'hours', align: 'left', render: filled((r) => <span dir="ltr">{num(r.hours)}</span>) },
    {
      title: 'ימים בשבוע', key: 'dpw', align: 'left',
      render: filled((r) => <Avg row={r} field="avg_days_per_week" title="ממוצע ימי עבודה בשבוע" places={1} />),
    },
    {
      title: 'שעות ליום', key: 'hpd', align: 'left',
      render: filled((r) => <Avg row={r} field="avg_hours_per_day" title="ממוצע שעות ליום" />),
    },
    {
      title: 'שעות בשבוע', key: 'hpw', align: 'left',
      render: filled((r) => <Avg row={r} field="avg_hours_per_week" title="ממוצע שעות בשבוע" />),
    },
    { title: 'בערב המנוחה', key: 'eve', align: 'left', render: filled((r) => r.eve_of_rest_days) },
    { title: 'ביום המנוחה', key: 'rest', align: 'left', render: filled((r) => r.rest_day_days) },
  ];
  return <Table size="small" columns={columns} dataSource={data} pagination={false} rowClassName={(r) => (r.missing ? 'doc-row-missing' : '')} />;
}
