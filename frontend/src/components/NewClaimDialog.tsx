/**
 * "עריכת תביעה חדשה": what "לקוח חדש" opens. The questionnaire is a separate project; the wizard only
 * takes in the files it saves in the Drive folder (user, 21.12.2026), so there is one source.
 * Step 1 (choose): ready questionnaires, the longest waiting first (recommended), those waiting for
 * completion, and updates to clients already taken in. Or an empty client.
 * Step 2 (confirm): the wizard proposes the client's name, ID number and defendant from the
 * questionnaire; the user confirms or corrects them, and only then the client opens.
 * Backend: /questionnaires/inbox, /questionnaires/preview, /cases/import (questionnaire_file).
 */
import { useEffect, useState } from 'react';
import { Alert, Button, Collapse, Empty, Input, Modal } from 'antd';
import { FolderOutlined } from '@ant-design/icons';
import { importCase } from '../app/caseTransfer';
import { hub } from '../hub/api';
import { sectionHelp } from '../helpTexts';
import { HelpLabel } from './Help';
import { questionnaireInbox } from './questionnaireInbox';
import QuestionnaireSummary from './QuestionnaireSummary';
import QuestionnaireUpdate from './QuestionnaireUpdate';
import { useReadyQuestionnaires } from './useReadyQuestionnaires';
import type { ClientDetails, InboxItem, Preview } from './questionnaireInbox';
import { NOT_DONE, errorText, showError } from '../app/notify';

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
  const { ready, pending, updates, inLawPalace, invalid, folder, load } = useReadyQuestionnaires();
  const [preview, setPreview] = useState<(Preview & { file: string }) | null>(null);
  const [details, setDetails] = useState<ClientDetails | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  const [updating, setUpdating] = useState<InboxItem | null>(null);
  useEffect(() => { if (open) load(); }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  const close = () => { setPreview(null); setDetails(null); onClose(); };
  const choose = async (file: string) => {
    setBusy(file);
    try {
      const p = await questionnaireInbox.preview(file);
      setPreview({ ...p, file });
      setDetails(p.details);
    } catch (e) {
      showError(errorText(e, NOT_DONE));
    }
    setBusy(null);
  };
  const openClient = async () => {
    if (!preview || !details) return;
    setBusy('open');
    const { full_name: _full, ...fields } = details;
    await importCase({ questionnaire_file: preview.file, details: fields }, (caseId) => {
      close();
      onOpenClient(caseId);
    });
    setBusy(null);
  };
  const pickFolder = async () => {
    try {
      const p = await hub.pick('folder');
      if (p) { await questionnaireInbox.setPath(p); load(); }
    } catch (e) { showError(errorText(e, NOT_DONE)); }
  };
  const row = (i: InboxItem, n: number, primary: boolean) => (
    <li key={i.file}>
      <span className="questionnaire-inbox-name">{i.name}{i.brief ? ` (${i.brief})` : ''}</span>
      {primary && n === 0 && ready.length > 1 && <span className="questionnaire-inbox-ready">מומלץ ראשון</span>}
      {!primary && i.stale && <span className="questionnaire-inbox-stale">{waitText(i.waiting_days)}</span>}
      {i.handover && <span className="questionnaire-inbox-handover">להמשך אצל חנוך</span>}
      <span className="questionnaire-inbox-meta">
        {primary ? `הושלם ב-${shownDate(i)}. ${waitText(i.waiting_days)}` : `${i.missing ? `חסרות ${i.missing} תשובות. ` : ''}${i.asleep === null ? '' : `נסרין הרדימה${i.asleep ? `, מחכים ל: ${i.asleep}` : ''}. `}${i.blocking.join(' ')}`}
        {i.bad_answers.length > 0 && <span title={i.bad_answers.join('\n')}> {i.bad_answers.length === 1 ? 'תשובה אחת אינה' : `${i.bad_answers.length} תשובות אינן`} בתבנית של האשף.</span>}
      </span>
      <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
      <Button type={primary ? 'primary' : 'default'} loading={busy === i.file} onClick={() => choose(i.file)}>
        בחירה
      </Button>
    </li>
  );

  return (
    <>
      <Modal
        open={open}
        title={<HelpLabel text="עריכת תביעה חדשה" help={sectionHelp.questionnaire} />}
        footer={null}
        onCancel={close}
        destroyOnClose
        width={760}
      >
        {!preview && (
          <>
            <div className="new-claim-banner">בוחרים את השאלון שממנו נפתח הלקוח. מומלץ להתחיל מהממתין הכי הרבה זמן.</div>
            <h4 className="questionnaire-inbox-heading">שאלונים מהדרייב: מוכנים להכנה ({ready.length})</h4>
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
            {updates.length > 0 && (
              <>
                <h4 className="questionnaire-inbox-heading">יש עדכון מנסרין ללקוח שכבר נקלט ({updates.length})</h4>
                <ul className="questionnaire-inbox">
                  {updates.map((i) => (
                    <li key={i.file}>
                      <span className="questionnaire-inbox-name">{i.name}</span>
                      <span className="questionnaire-inbox-meta">עודכן ב-{shownDate(i)}</span>
                      <Button onClick={() => setUpdating(i)}>הצגת השינויים</Button>
                    </li>
                  ))}
                </ul>
              </>
            )}
            {invalid.length > 0 && (
              <Alert
                type="warning"
                showIcon
                message={invalid.length === 1 ? 'קובץ אחד אינו בתבנית של האשף, ולא ניתן לקלוט אותו.' : `${invalid.length} קבצים אינם בתבנית של האשף, ולא ניתן לקלוט אותם.`}
                description={<ul>{invalid.map((x) => <li key={x.file}><bdi>{x.file}</bdi>: {x.reason}</li>)}</ul>}
              />
            )}
            {inLawPalace > 0 && (
              <p className="questionnaire-inbox-meta">
                {inLawPalace === 1 ? 'שאלון אחד לא מוצג' : `${inLawPalace} שאלונים לא מוצגים`}, כי הלקוח כבר קיים בהיכל המשפט.
              </p>
            )}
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
                description={"אפשר לפתוח אותו, או לפתוח לקוח חדש בכל זאת."}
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
      <QuestionnaireUpdate
        file={updating?.file ?? null}
        name={updating?.name ?? ''}
        onClose={() => setUpdating(null)}
        onApplied={(caseId) => { setUpdating(null); close(); onOpenClient(caseId); }}
      />
    </>
  );
}
