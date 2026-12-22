import { useState } from 'react';
import { Button, Modal, Radio, Space, message } from 'antd';
import { CloudUploadOutlined } from '@ant-design/icons';
import { formatWhen } from './officeSync';

const SYNC_FAILED = 'הלקוחות לא סונכרנו. יש לבדוק שהנייד מחובר לרשת המשרד, ולנסות שוב.';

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
  computer: string;
  uploaded: number;
  left: SyncItem[];
  matters_unreadable: boolean;
}

type Choice = 'both' | 'laptop';

const uploadedText = (n: number) =>
  n === 0 ? 'לא היו לקוחות להעלות.' : n === 1 ? 'לקוח אחד הועלה לתיקיית המשרד.' : `${n} לקוחות הועלו לתיקיית המשרד.`;

/** The version in the office folder: the computer that saved it, when it is another known one */
const officeSide = (i: SyncItem, here: string) =>
  i.main_by && i.main_by !== here ? <>במחשב <bdi>{i.main_by}</bdi></> : <>בתיקיית המשרד</>;

/** Why a client was left as it is, for the summary. here: this computer's name */
function reason(i: SyncItem, here: string) {
  switch (i.status) {
    case 'locked': return <>פתוח כרגע לעריכה במחשב <bdi>{i.computer}</bdi>. הוא יועלה בסנכרון הבא.</>;
    case 'office_newer': return <>הגרסה שנשמרה {officeSide(i, here)} חדשה יותר. הגרסה שבמחשב <bdi>{here}</bdi> לא השתנתה.</>;
    case 'deleted': return <>נמחק מתיקיית המשרד אחרי הסנכרון הקודם, ולכן לא הועלה שוב. הוא עדיין שמור במחשב <bdi>{here}</bdi>.</>;
    case 'office_unreadable': return <>הקובץ שבתיקיית המשרד פגום, ולכן לא הוחלף. הגרסה שבמחשב <bdi>{here}</bdi> שמורה.</>;
    case 'laptop_unreadable': return <>הקובץ שבמחשב <bdi>{here}</bdi> פגום, ולכן לא הועלה.</>;
    default: return <>השתנה גם במחשב <bdi>{here}</bdi> וגם {officeSide(i, here)}, ולא הועלה הפעם.</>;
  }
}

async function post(url: string, body?: unknown) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => null);
  const data = r ? await r.json().catch(() => ({})) : {};
  if (!r?.ok) throw new Error(typeof data.detail === 'string' ? data.detail : SYNC_FAILED);
  return data;
}

/** "סנכרון": uploads to the office folder every client changed on this laptop. Asks only about
 *  clients that changed on both sides; "both versions" is chosen in advance, so nothing is lost. */
export default function SyncButton({ onDone, disabled, primary }: { onDone: () => void; disabled?: boolean; primary?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [conflicts, setConflicts] = useState<SyncItem[] | null>(null);
  const [here, setHere] = useState('');
  const [choices, setChoices] = useState<Record<string, Choice>>({});

  const failed = (e: unknown) =>
    Modal.error({ title: 'סנכרון', content: e instanceof Error ? e.message : SYNC_FAILED, okText: 'סגור' });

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
                <div key={i.case_id} className="sync-item"><b><bdi>{i.name}</bdi></b><div>{reason(i, result.computer)}</div></div>
              ))}
              {result.matters_unreadable && <p>הקובץ שבו שמור השיוך של הלקוחות לתיקים בתיקיית המשרד פגום, ולכן השיוך לא עודכן.</p>}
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
    message.destroy(); // the previous result must not cover the window that opens now
    setBusy(true);
    try {
      const data = await post('/cases/sync/preview');
      const found = ((data.items ?? []) as SyncItem[]).filter((i) => i.status === 'conflict');
      if (found.length) {
        setChoices(Object.fromEntries(found.map((i) => [i.case_id, 'both' as Choice])));
        setHere(data.computer ?? '');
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
            <div>הלקוח השתנה גם במחשב <bdi>{here}</bdi> וגם {officeSide(i, here)}.</div>
            <div>במחשב <bdi>{here}</bdi> נשמר ב-<bdi>{formatWhen(i.laptop_modified)}</bdi>.</div>
            {i.main_modified && <div>{officeSide(i, here)} נשמר ב-<bdi>{formatWhen(i.main_modified)}</bdi>.</div>}
            <Radio.Group
              value={choices[i.case_id]}
              onChange={(e) => setChoices((c) => ({ ...c, [i.case_id]: e.target.value }))}
            >
              <Space direction="vertical">
                <Radio value="both">לשמור את שתי הגרסאות</Radio>
                <Radio value="laptop">להחליף את הגרסה שנשמרה {officeSide(i, here)} (היא תישמר בתיקייה "גרסאות קודמות")</Radio>
              </Space>
            </Radio.Group>
          </div>
        ))}
      </Modal>
    </>
  );
}
