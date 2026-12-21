/**
 * Sending a case as a file, and taking in a received one.
 * The backend side is backend/app/case_transfer.py.
 */
import { Button, Modal, message } from 'antd';

/** Extensions of files that hold a case: shared (.ashaf), saved (.case) or an intake questionnaire (.txt). */
export const CASE_FILE_ACCEPT = '.ashaf,.case,.txt';

export const isCaseFileName = (name: string) => /\.(ashaf|case|txt)$/i.test(name);

type ImportStatus = 'imported' | 'exists' | 'conflict' | 'replaced' | 'copied' | 'too_new' | 'invalid';

interface ImportResult {
  status: ImportStatus;
  case_id: string | null;
  case_name: string | null;
  message: string | null;
}

/** file = a questionnaire in the synced Drive folder (שאלונים חדשים); questionnaire_file = the
 * folder file a questionnaire continued in the wizard came from (its client keeps the link);
 * details = the client details the user confirmed before opening (questionnaire only). */
type ImportSource = { content: string; questionnaire_file?: string; details?: Record<string, string> } | { token: string } | { file: string };

const shownName = (name: string | null) => (name ? `"${name}"` : 'הלקוח');

async function postImport(source: ImportSource, mode: 'ask' | 'replace' | 'copy'): Promise<ImportResult | null> {
  try {
    const r = 'file' in source
      ? await fetch('/questionnaires/inbox/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(source),
      })
      : await fetch('/cases/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...source, mode }),
      });
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

/**
 * Take in a received case and open it.
 * An identical case already here just opens; a changed version of one asks replace / keep both.
 */
export async function importCase(source: ImportSource, onOpen: (caseId: string) => void, mode: 'ask' | 'replace' | 'copy' = 'ask'): Promise<void> {
  const result = await postImport(source, mode);
  if (!result) {
    message.error('קליטת הלקוח נכשלה');
    return;
  }
  switch (result.status) {
    case 'imported':
    case 'replaced':
    case 'copied':
      message.success(`${shownName(result.case_name)} נקלט ונשמר ברשימת הלקוחות.`);
      onOpen(result.case_id!);
      return;
    case 'exists':
      message.info(`${shownName(result.case_name)} כבר נמצא אצלך בדיוק כפי שהוא, ולכן הוא נפתח.`);
      onOpen(result.case_id!);
      return;
    case 'conflict': {
      const modal = Modal.confirm({
        title: 'הלקוח כבר קיים אצלך, עם נתונים אחרים',
        content: `${shownName(result.case_name)} נמצא כבר ברשימת הלקוחות, והקובץ שהתקבל שונה ממנו. מה לעשות?`,
        okText: 'לשמור את שניהם',
        cancelText: 'ביטול',
        onOk: () => importCase(source, onOpen, 'copy'),
        footer: (_, { OkBtn, CancelBtn }) => (
          <>
            <CancelBtn />
            <Button
              danger
              onClick={() => {
                modal.destroy();
                importCase(source, onOpen, 'replace');
              }}
            >
              להחליף את הקיים
            </Button>
            <OkBtn />
          </>
        ),
      });
      return;
    }
    default:
      Modal.error({ title: 'לא ניתן לפתוח את הקובץ', content: result.message, okText: 'סגור' });
  }
}

/** Ask the user for a case file and take it in. */
export function pickAndImportCase(onOpen: (caseId: string) => void): void {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = CASE_FILE_ACCEPT;
  input.onchange = async () => {
    const file = input.files?.[0];
    if (file) await importCase({ content: await file.text() }, onOpen);
  };
  input.click();
}

/** Save the case as a file on the desktop (Explorer opens with it selected). */
export async function shareCase(caseId: string): Promise<void> {
  try {
    const r = await fetch(`/cases/${encodeURIComponent(caseId)}/share`, { method: 'POST' });
    const data = await r.json();
    if (!r.ok) {
      message.error(data.detail || 'שמירת הקובץ נכשלה');
      return;
    }
    Modal.success({
      title: 'הקובץ מוכן לשליחה',
      content: (
        <>
          <p>
            הקובץ <b>{data.file_name}</b> נשמר על שולחן העבודה.
          </p>
          <p>
            כדי לשלוח אותו, גוררים אותו לשיחת ווטסאפ במחשב או מצרפים אותו למייל. מי שמקבל את הקובץ פותח אותו בלחיצה כפולה.
          </p>
        </>
      ),
      okText: 'הבנתי',
    });
  } catch {
    message.error('שמירת הקובץ נכשלה');
  }
}
