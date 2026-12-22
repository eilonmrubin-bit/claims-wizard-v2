import { useState } from 'react';
import { Button, Modal, Radio, Space, message } from 'antd';
import { CloudUploadOutlined } from '@ant-design/icons';
import { formatWhen } from './officeSync';

type Status = 'new' | 'updated' | 'conflict' | 'locked' | 'office_newer' | 'deleted' | 'office_unreadable' | 'laptop_unreadable';

/** One client in the sync (backend app/case_sync.py) */
interface SyncItem {
  case_id: string;
  name: string;
  status: Status;
  laptop_modified?: string;
  main_modified?: string;
  main_by?: string;
  computer?: string | null;
}

interface SyncResult {
  uploaded: number;
  left: SyncItem[];
  matters_unreadable: boolean;
}

type Choice = 'both' | 'laptop' | 'skip';

const uploadedText = (n: number) =>
  n === 0 ? 'לא היו לקוחות להעלות.' : n === 1 ? 'לקוח אחד הועלה לתיקיית המשרד.' : `${n} לקוחות הועלו לתיקיית המשרד.`;

/** Why a client was left as it is, for the summary */
function reason(i: SyncItem) {
  switch (i.status) {
    case 'locked': return <>פתוח כרגע לעריכה במחשב <bdi>{i.computer}</bdi>. הוא יועלה בסנכרון הבא.</>;
    case 'office_newer': return 'במשרד יש גרסה חדשה יותר. הגרסה שבנייד לא השתנתה.';
    case 'deleted': return 'נמחק במשרד אחרי הסנכרון הקודם, ולכן לא הועלה שוב. הוא עדיין שמור בנייד.';
    case 'office_unreadable': return 'הקובץ שבמשרד פגום, ולכן לא הוחלף. הגרסה שבנייד שמורה.';
    case 'laptop_unreadable': return 'הקובץ שבנייד פגום, ולכן לא הועלה.';
    default: return 'השתנה גם בנייד וגם במשרד, ולא הועלה הפעם.';
  }
}

async function post(url: string, body?: unknown) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => null);
  const data = r ? await r.json().catch(() => ({})) : {};
  if (!r?.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'הסנכרון נכשל.');
  return data;
}

/** "סנכרון": uploads to the office folder every client changed on this laptop. Asks only about
 *  clients that changed on both sides; "both versions" is chosen in advance, so nothing is lost. */
export default function SyncButton({ onDone, disabled, primary }: { onDone: () => void; disabled?: boolean; primary?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [conflicts, setConflicts] = useState<SyncItem[] | null>(null);
  const [choices, setChoices] = useState<Record<string, Choice>>({});

  const failed = (e: unknown) =>
    Modal.error({ title: 'סנכרון', content: e instanceof Error ? e.message : 'הסנכרון נכשל.', okText: 'סגור' });

  const upload = async (picked: Record<string, Choice>) => {
    setBusy(true);
    try {
      const result: SyncResult = await post('/cases/sync/apply', { choices: picked });
      setConflicts(null);
      if (result.left.length === 0 && !result.matters_unreadable) {
        message.success(result.uploaded ? uploadedText(result.uploaded) : 'הכול מסונכרן. אין מה להעלות.');
      } else {
        Modal.info({
          icon: null,
          title: 'סיכום הסנכרון',
          okText: 'סגור',
          width: 600,
          content: (
            <div className="sync-summary">
              <p>{uploadedText(result.uploaded)}</p>
              {result.left.map((i) => (
                <div key={i.case_id} className="sync-item"><b><bdi>{i.name}</bdi></b><div>{reason(i)}</div></div>
              ))}
              {result.matters_unreadable && <p>הקובץ שבו שמור השיוך של הלקוחות לתיקים במשרד פגום, ולכן השיוך לא עודכן.</p>}
            </div>
          ),
        });
      }
    } catch (e) {
      setConflicts(null);
      failed(e);
    } finally {
      setBusy(false);
      onDone();
    }
  };

  const start = async () => {
    setBusy(true);
    try {
      const data = await post('/cases/sync/preview');
      const found = ((data.items ?? []) as SyncItem[]).filter((i) => i.status === 'conflict');
      if (found.length) {
        setChoices(Object.fromEntries(found.map((i) => [i.case_id, 'both' as Choice])));
        setConflicts(found);
        setBusy(false);
        return;
      }
    } catch (e) {
      setBusy(false);
      failed(e);
      return;
    }
    await upload({});
  };

  return (
    <>
      <Button icon={<CloudUploadOutlined />} type={primary ? 'primary' : 'default'} disabled={disabled}
        loading={busy && !conflicts} onClick={start}>סנכרון</Button>
      <Modal
        open={!!conflicts}
        title="סנכרון"
        okText="סנכרון"
        cancelText="ביטול"
        onOk={() => upload(choices)}
        onCancel={() => setConflicts(null)}
        confirmLoading={busy}
        width={620}
        destroyOnHidden
      >
        {conflicts?.map((i) => (
          <div key={i.case_id} className="sync-item">
            <b><bdi>{i.name}</bdi></b>
            <div>הלקוח השתנה גם בנייד וגם במשרד.</div>
            <div>
              בנייד נשמר ב-<bdi>{formatWhen(i.laptop_modified)}</bdi>.
              {i.main_modified && <> במשרד נשמר ב-<bdi>{formatWhen(i.main_modified)}</bdi>
                {i.main_by && <>, במחשב <bdi>{i.main_by}</bdi></>}.</>}
            </div>
            <Radio.Group
              value={choices[i.case_id]}
              onChange={(e) => setChoices((c) => ({ ...c, [i.case_id]: e.target.value }))}
            >
              <Space direction="vertical">
                <Radio value="both">לשמור את שתי הגרסאות</Radio>
                <Radio value="laptop">להחליף את הגרסה שבמשרד (הקודמת תישמר בתיקייה "גרסאות קודמות")</Radio>
                <Radio value="skip">לא להעלות עכשיו</Radio>
              </Space>
            </Radio.Group>
          </div>
        ))}
      </Modal>
    </>
  );
}
