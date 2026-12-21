/**
 * "עריכת תביעה חדשה": what "לקוח חדש" on the home screen opens (user's plan, 21.12.2026).
 * Step 1 (choose): the questionnaire the client is opened from. Source א: ready questionnaires
 * the staffer saved to the Drive folder, the longest waiting first (recommended). Source ב: a
 * questionnaire the user has: a file, a pasted WhatsApp message, or one filled now. Or an empty
 * client, as before.
 * Step 2 (confirm): the wizard proposes the client's name, ID number and defendant from the
 * questionnaire; the user confirms or corrects them, and only then the client opens.
 * Backend: /questionnaires/inbox, /questionnaires/preview, /cases/import (details).
 */
import { useEffect, useRef, useState } from 'react';
import { Alert, Button, Collapse, Empty, Input, Modal, message } from 'antd';
import { FolderOutlined } from '@ant-design/icons';
import { importCase } from '../app/caseTransfer';
import { hub } from '../hub/api';
import { questionnaireInbox } from './questionnaireInbox';
import QuestionnaireSummary from './QuestionnaireSummary';
import QuestionnaireForm from './QuestionnaireForm';
import { useReadyQuestionnaires } from './useReadyQuestionnaires';
import type { ClientDetails, InboxItem, Preview } from './questionnaireInbox';

const shownDate = (item: InboxItem) =>
  new Date(item.filled_at || item.modified * 1000).toLocaleDateString('he-IL', { day: '2-digit', month: '2-digit', year: 'numeric' }).replace(/\//g, '.');
const waitText = (days: number) => (days === 0 ? 'הושלם היום' : days === 1 ? 'ממתין יום אחד' : `ממתין ${days} ימים`);

const FIELDS: [keyof ClientDetails, string][] = [
  ['first_name', 'שם פרטי'], ['last_name', 'שם משפחה'], ['id_number', 'מספר זהות'],
  ['defendant_name', 'הנתבע'], ['defendant_id', 'ח"פ או ת"ז של הנתבע'],
];

export default function NewClaimDialog({ open, onClose, onOpenClient, onNewEmpty }: {
  open: boolean;
  onClose: () => void;
  onOpenClient: (caseId: string) => void;
  onNewEmpty: () => void;
}) {
  const { ready, pending, folder, load } = useReadyQuestionnaires();
  const [preview, setPreview] = useState<(Preview & { file?: string }) | null>(null);
  const [details, setDetails] = useState<ClientDetails | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  const [pasting, setPasting] = useState('');
  const [filling, setFilling] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) load(); }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  const close = () => { setPreview(null); setDetails(null); setPasting(''); onClose(); };
  const choose = async (key: string, source: { file: string } | { content: string }) => {
    setBusy(key);
    try {
      const p = await questionnaireInbox.preview(source);
      setPreview({ ...p, file: 'file' in source ? source.file : undefined });
      setDetails(p.details);
    } catch (e) {
      message.error((e as Error).message);
    }
    setBusy(null);
  };
  const openClient = async () => {
    if (!preview || !details) return;
    setBusy('open');
    const { full_name: _full, ...fields } = details;
    await importCase({ content: preview.content, questionnaire_file: preview.file, details: fields }, (caseId) => {
      close();
      onOpenClient(caseId);
    });
    setBusy(null);
  };
  const pickFolder = async () => {
    try {
      const p = await hub.pick('folder');
      if (p) { await questionnaireInbox.setPath(p); load(); }
    } catch (e) { message.error((e as Error).message); }
  };
  const readFile = async (f: File | undefined) => {
    if (f) choose('local', { content: await f.text() });
  };

  const row = (i: InboxItem, n: number, primary: boolean) => (
    <li key={i.file}>
      <span className="questionnaire-inbox-name">{i.name}{i.brief ? ` (${i.brief})` : ''}</span>
      {primary && n === 0 && ready.length > 1 && <span className="questionnaire-inbox-ready">מומלץ ראשון</span>}
      {!primary && i.stale && <span className="questionnaire-inbox-stale">{waitText(i.waiting_days)}</span>}
      <span className="questionnaire-inbox-meta">
        {primary ? `הושלם ב-${shownDate(i)}. ${waitText(i.waiting_days)}` : `${i.missing ? `חסרות ${i.missing} תשובות. ` : ''}${i.blocking.length ? 'יש דגל אדום.' : ''}`}
      </span>
      <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
      <Button type={primary ? 'primary' : 'default'} loading={busy === i.file} onClick={() => choose(i.file, { file: i.file })}>
        בחירה
      </Button>
    </li>
  );

  return (
    <>
      <Modal
        open={open}
        title="עריכת תביעה חדשה"
        footer={null}
        onCancel={close}
        destroyOnClose
        width={760}
      >
        {!preview && (
          <>
            <div className="new-claim-banner">בוחרים את השאלון שממנו נפתח הלקוח. מומלץ להתחיל מהממתין הכי הרבה זמן.</div>
            <h4 className="questionnaire-inbox-heading">א. מנסרין, מהדרייב: מוכנים להכנה ({ready.length})</h4>
            {(!folder.set || !folder.found) && (
              <p>
                {folder.set ? 'תיקיית השאלונים לא נמצאת במחשב. יש לבדוק ש-Google Drive פועל.' : 'לא נמצאה בדרייב תיקייה בשם "תיקים חדשים להכנה".'}{' '}
                <Button icon={<FolderOutlined />} onClick={pickFolder}>איפה תיקיית השאלונים?</Button>
              </p>
            )}
            {folder.set && folder.found && ready.length === 0 && (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="אין כרגע שאלונים מלאים שמחכים להכנה." />
            )}
            {ready.length > 0 && <ul className="questionnaire-inbox">{ready.map((i, n) => row(i, n, true))}</ul>}
            {pending.length > 0 && (
              <Collapse
                ghost
                items={[{
                  key: 'pending',
                  label: `ממתינים להשלמה (${pending.length})${pending.some((i) => i.stale) ? ', יש שממתינים זמן רב' : ''}`,
                  children: <ul className="questionnaire-inbox">{pending.map((i, n) => row(i, n, false))}</ul>,
                }]}
              />
            )}
            <h4 className="questionnaire-inbox-heading">ב. שאלון שנמצא אצלי</h4>
            <p className="questionnaire-inbox-new">
              <Button loading={busy === 'local'} onClick={() => fileInput.current?.click()}>בחירת קובץ שאלון מהמחשב</Button>
              <Button onClick={() => setFilling(true)}>מילוי שאלון עכשיו עם הלקוח</Button>
              <input ref={fileInput} type="file" accept=".txt,text/plain" hidden onChange={(e) => { readFile(e.target.files?.[0]); e.target.value = ''; }} />
            </p>
            <Collapse
              ghost
              items={[{
                key: 'paste',
                label: 'הדבקת שאלון מוואטסאפ',
                children: (
                  <>
                    <Input.TextArea value={pasting} onChange={(e) => setPasting(e.target.value)} autoSize={{ minRows: 4, maxRows: 10 }} aria-label="תוכן השאלון" />
                    <Button style={{ marginTop: 8 }} disabled={!pasting.includes('#שאלון:')} loading={busy === 'paste'} onClick={() => choose('paste', { content: pasting })}>
                      המשך
                    </Button>
                  </>
                ),
              }]}
            />
            <div className="new-claim-empty">
              אין שאלון?{' '}
              <Button onClick={() => { close(); onNewEmpty(); }}>לקוח חדש ריק</Button>
            </div>
          </>
        )}
        {preview && details && (
          <>
            <p>אלה הפרטים שנמצאו בשאלון. אפשר לתקן לפני הפתיחה.</p>
            {FIELDS.map(([key, label]) => (
              <label key={key} className="new-claim-field">
                <span>{label}</span>
                <Input value={details[key]} onChange={(e) => setDetails({ ...details, [key]: e.target.value })} />
              </label>
            ))}
            {details.full_name && (
              <p className="questionnaire-inbox-meta">
                השם המלא בשאלון: "{details.full_name}". האשף מציע שם פרטי ושם משפחה כמו בכתב התביעה.
              </p>
            )}
            {preview.existing_case_id && (
              <Alert
                type="warning"
                showIcon
                message="כבר יש באשף לקוח עם מספר הזהות הזה."
                description={'אפשר לפתוח אותו, ולהכניס בו תשובות חדשות מהכרטיס "שאלונים", או לפתוח לקוח חדש בכל זאת.'}
                action={<Button onClick={() => { const id = preview.existing_case_id as string; close(); onOpenClient(id); }}>פתיחת הלקוח הקיים</Button>}
              />
            )}
            <div className="new-claim-actions">
              <Button onClick={() => { setPreview(null); setDetails(null); }}>חזרה</Button>
              <Button type="primary" loading={busy === 'open'} disabled={!details.first_name.trim()} onClick={openClient}>
                פתיחת הלקוח
              </Button>
            </div>
          </>
        )}
      </Modal>
      <QuestionnaireSummary file={viewing} onClose={() => setViewing(null)} />
      <QuestionnaireForm
        open={filling}
        text={null}
        title="שאלון קליטה במשרד"
        onClose={() => setFilling(false)}
        onImport={(content) => { setFilling(false); choose('local', { content }); }}
      />
    </>
  );
}
