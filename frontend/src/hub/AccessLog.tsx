/** Settings › כלים › יומן גישה: what the registered tools read from the wizard, newest first. */
import { useEffect, useState } from 'react';
import { Table } from 'antd';
import { hub } from './api';
import type { AccessLogEntry, HubTool } from './api';

const ACTIONS: Record<string, string> = {
  opened: 'נפתח מהאשף',
  settings: 'הגדרות המשרד',
  clients: 'רשימת הלקוחות',
  client: 'פרטי לקוח',
  'library/status': 'מצב המאגר',
  'search:all': 'חיפוש במאגר',
  'search:clients': 'חיפוש לקוחות',
  'search:documents': 'חיפוש במסמכים',
  'search:folders': 'חיפוש לפי שם תיק',
  'no-key': 'פנייה בלי מפתח',
  key: 'מפתח לא מוכר',
};

const actionText = (a: string) =>
  ACTIONS[a] ?? (a.startsWith('search:industry:') ? 'חיפוש לפי ענף' : a.startsWith('search') ? 'חיפוש במאגר' : a);

const formatTime = (iso: string) => {
  const [d, t] = iso.split('T');
  const [y, m, day] = d.split('-');
  return `${day}.${m}.${y} ${t.slice(0, 5)}`;
};

export default function AccessLog() {
  const [entries, setEntries] = useState<AccessLogEntry[] | null>(null);
  const [tools, setTools] = useState<HubTool[]>([]);
  const [names, setNames] = useState<Record<string, string>>({});

  useEffect(() => {
    hub.accessLog().then(setEntries).catch(() => setEntries([]));
    hub.tools().then(setTools).catch(() => undefined);
    hub.clients().then((cs) => setNames(Object.fromEntries(cs.map((c) => [c.case_id, c.case_name])))).catch(() => undefined);
  }, []);

  const toolName = (id: string) => (id === 'unknown' ? 'לא מוכר' : tools.find((t) => t.id === id)?.name ?? id);

  if (entries && entries.length === 0) return <div className="hub-log-empty">אף כלי עדיין לא פנה לאשף.</div>;
  return (
    <Table<AccessLogEntry>
      className="hub-log"
      size="small"
      loading={entries === null}
      dataSource={entries ?? []}
      rowKey={(e, i) => `${e.time}-${i}`}
      pagination={{ pageSize: 10, hideOnSinglePage: true, showSizeChanger: false }}
      columns={[
        { title: 'מועד', dataIndex: 'time', render: formatTime, width: 130 },
        { title: 'כלי', dataIndex: 'tool', render: toolName },
        { title: 'פעולה', dataIndex: 'action', render: actionText },
        { title: 'לקוח', dataIndex: 'client_id', render: (v?: string) => (v ? names[v] ?? v : '') },
        { title: 'תוצאה', dataIndex: 'allowed', render: (ok: boolean) => (ok ? 'אושר' : <span className="hub-log-denied">נחסם</span>) },
      ]}
    />
  );
}
