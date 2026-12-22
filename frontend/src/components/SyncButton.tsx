import { useEffect, useState } from 'react';
import { Button, Modal, Radio, Space, Spin, message } from 'antd';
import { CloudUploadOutlined } from '@ant-design/icons';

const SYNC_FAILED = 'הלקוחות לא הועברו. יש לבדוק שהנייד מחובר לרשת המשרד, ולנסות שוב.';

/** One client in the transfer preview (backend app/case_sync.py) */
interface SyncItem {
  case_id: string;
  name: string;
  status: 'new' | 'updated' | 'conflict' | 'locked';
  laptop_modified?: string;
  main_modified?: string;
  main_by?: string;
  computer?: string;
}

type Choice = 'laptop' | 'main' | 'both' | 'skip';

const when = (iso?: string) => {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()} בשעה ${p(d.getHours())}:${p(d.getMinutes())}`;
};

const STATUS_TEXT: Record<SyncItem['status'], string> = {
  new: 'לקוח חדש, יועתק למערכת הראשית.',
  updated: 'השתנה בנייד, יעודכן במערכת הראשית.',
  conflict: 'השתנה גם בנייד וגם במערכת הראשית.',
  locked: 'פתוח כרגע לעריכה במערכת הראשית, ולכן לא יועבר הפעם.',
};

/** "העברה למערכת הראשית": on a laptop that saves clients on its own disk, copies to the office's
 *  shared folder every client changed on the laptop. Shown only when the main system's folder is set. */
export default function SyncButton({ onDone }: { onDone: () => void }) {
  const [enabled, setEnabled] = useState(false);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [items, setItems] = useState<SyncItem[]>([]);
  const [unchanged, setUnchanged] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [choices, setChoices] = useState<Record<string, Choice>>({});

  useEffect(() => {
    fetch('/cases/sync').then((r) => r.json()).then((s) => setEnabled(!!s.main && !!s.available)).catch(() => undefined);
  }, []);

  const start = async () => {
    setOpen(true);
    setLoading(true);
    setError(null);
    setChoices({});
    try {
      const r = await fetch('/cases/sync/preview', { method: 'POST' });
      const data = await r.json();
      if (!r.ok) { setError(typeof data.detail === 'string' ? data.detail : SYNC_FAILED); return; }
      setItems(data.items || []);
      setUnchanged(data.unchanged || 0);
    } catch {
      setError(SYNC_FAILED);
    } finally {
      setLoading(false);
    }
  };

  const transfer = async () => {
    setBusy(true);
    try {
      const sent = Object.fromEntries(Object.entries(choices).filter(([, v]) => v !== 'skip'));
      const r = await fetch('/cases/sync/apply', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ choices: sent }),
      });
      const data = await r.json();
      if (!r.ok) { setError(typeof data.detail === 'string' ? data.detail : SYNC_FAILED); return; }
      const moved = data.copied + data.updated + data.both;
      message.success(`הועברו ${moved} לקוחות למערכת הראשית.${data.from_main ? ` ${data.from_main} עודכנו בנייד מהמערכת הראשית.` : ''}`);
      setOpen(false);
      onDone();
    } catch {
      setError(SYNC_FAILED);
    } finally {
      setBusy(false);
    }
  };

  if (!enabled) return null;
  const work = items.filter((i) => i.status !== 'locked').length;
  return (
    <>
      <Button icon={<CloudUploadOutlined />} onClick={start}>העברה למערכת הראשית</Button>
      <Modal
        open={open}
        title="העברה למערכת הראשית"
        okText="העבר"
        cancelText="סגור"
        onOk={transfer}
        onCancel={() => setOpen(false)}
        okButtonProps={{ disabled: loading || !!error || work === 0 }}
        confirmLoading={busy}
        width={620}
        destroyOnHidden
      >
        {loading ? (
          <div style={{ textAlign: 'center', padding: 24 }}><Spin /></div>
        ) : error ? (
          <div role="alert">{error}</div>
        ) : items.length === 0 ? (
          <p>אין מה להעביר. כל הלקוחות שבנייד כבר נמצאים במערכת הראשית{unchanged ? ` (${unchanged} לקוחות)` : ''}.</p>
        ) : (
          <Space direction="vertical" style={{ width: '100%' }} size="middle">
            {items.map((i) => (
              <div key={i.case_id} className="sync-item">
                <div><b>{i.name}</b></div>
                <div>{i.status === 'locked' ? <>פתוח כרגע לעריכה במחשב <bdi>{i.computer}</bdi>, ולכן לא יועבר הפעם.</> : STATUS_TEXT[i.status]}</div>
                {i.status === 'conflict' && (
                  <>
                    <div>
                      בנייד נשמר ב-<bdi>{when(i.laptop_modified)}</bdi>. במערכת הראשית נשמר ב-<bdi>{when(i.main_modified)}</bdi>
                      {i.main_by && <>, במחשב <bdi>{i.main_by}</bdi></>}.
                    </div>
                    <Radio.Group
                      value={choices[i.case_id] ?? 'skip'}
                      onChange={(e) => setChoices((c) => ({ ...c, [i.case_id]: e.target.value }))}
                    >
                      <Space direction="vertical">
                        <Radio value="laptop">לשמור את מה שבנייד</Radio>
                        <Radio value="main">לשמור את מה שבמערכת הראשית</Radio>
                        <Radio value="both">לשמור את שניהם</Radio>
                        <Radio value="skip">לא להעביר עכשיו</Radio>
                      </Space>
                    </Radio.Group>
                  </>
                )}
              </div>
            ))}
            {unchanged > 0 && <div>{unchanged} לקוחות נוספים כבר זהים במערכת הראשית.</div>}
          </Space>
        )}
      </Modal>
    </>
  );
}
