/** The raw day table as read from the report, with the source row of each day (for checking) */
import { Table } from 'antd';
import dayjs from 'dayjs';
import { formatDate } from '../../results/format';
import type { AttendanceDayRow } from './documentTypes';

const DAY_NAMES = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];

export default function DaysTable({ days }: { days: AttendanceDayRow[] }) {
  return (
    <Table
      size="small"
      rowKey="date"
      dataSource={days}
      pagination={{ pageSize: 31, showSizeChanger: false, hideOnSinglePage: true }}
      columns={[
        { title: 'תאריך', key: 'date', render: (_, d) => <span dir="ltr">{formatDate(d.date)}</span> },
        { title: 'יום', key: 'dow', render: (_, d) => DAY_NAMES[dayjs(d.date).day()] },
        {
          title: 'כניסה–יציאה',
          key: 'shifts',
          render: (_, d) => (d.shifts.length
            ? d.shifts.map((s) => <span key={s.start_time} dir="ltr" style={{ display: 'inline-block', marginInlineEnd: 12 }}>{s.start_time}–{s.end_time}</span>)
            : 'סה"כ שעות בלבד'),
        },
        { title: 'הפסקה (דקות)', key: 'break', align: 'left', render: (_, d) => d.break_minutes || '' },
        { title: 'שעות נטו', key: 'net', align: 'left', render: (_, d) => <span dir="ltr">{Number(d.net_hours.toFixed(2))}</span> },
        { title: 'שורה בקובץ', key: 'rows', align: 'left', render: (_, d) => d.source_rows.join(', ') },
      ]}
    />
  );
}
