/** Settings › כתב תביעה: the manager's wording. Opens עורך הנוסחים and loads the file downloaded from it. */
import { useEffect, useRef, useState } from 'react';
import { Button, Modal, Space, message } from 'antd';
import { EditOutlined, UndoOutlined, UploadOutlined, WarningOutlined } from '@ant-design/icons';
import { displayDate } from '../hub/api';
import type { SettingsRow } from '../hub/SettingsRow';
import { TRY_AGAIN, showError } from '../app/notify';

/** The manager's private page on claude.ai, outside the program: a link only. Nothing is sent to it. */
const WORDING_EDITOR = 'https://claude.ai/artifact/D84ma9cDH9KJdCTLKzxkpg';

interface WordingStatus {
  loaded: boolean;
  loaded_at: string | null;
  sentences: number;
  phrases: number;
  /** Changes in legal text: kept, not applied until verified (LEGAL_TEXT.md). */
  law: number;
  refused: { text: string; reason: string }[];
  /** Sentences the program has changed since: the manager's wording of them no longer applies. */
  outdated: string[];
}

async function call(method: 'GET' | 'POST' | 'DELETE', body?: string): Promise<WordingStatus> {
  const r = await fetch('/wording', { method, headers: { 'Content-Type': 'application/json' }, body });
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof data?.detail === 'string' ? data.detail : `הפעולה לא הושלמה. ${TRY_AGAIN}`);
  return data as WordingStatus;
}

const errorText = (e: unknown) => (e instanceof Error ? e.message : `הפעולה לא הושלמה. ${TRY_AGAIN}`);

/** The wordings that no longer apply, and what to do. */
function Outdated({ texts }: { texts: string[] }) {
  if (!texts.length) return null;
  return (
    <>
      <p>
        {texts.length === 1 ? 'תיקון אחד לא חל' : `${texts.length} תיקונים לא חלים`}, כי התוכנה כבר כותבת את המשפט אחרת.
        יש לתקן מחדש בעורך הנוסחים:
      </p>
      <ul>{texts.slice(0, 10).map((t) => <li key={t}>{t}</li>)}</ul>
    </>
  );
}

function report(s: WordingStatus) {
  Modal.info({
    title: 'הנוסחים נטענו',
    okText: 'הבנתי',
    width: 560,
    content: (
      <>
        <p>{s.sentences} נוסחים ו-{s.phrases} ביטויים חוזרים יופיעו מעכשיו בכל כתב תביעה ותצהיר חדשים. החישובים והסכומים לא השתנו.</p>
        {s.law > 0 && <p>{s.law} שינויים בטקסט משפטי לא הוחלו. הם ממתינים לאימות מול המקור.</p>}
        <Outdated texts={s.outdated} />
        {s.refused.length > 0 && (
          <>
            <p>{s.refused.length} נוסחים לא התקבלו, ובמקומם נשאר הנוסח הרגיל:</p>
            <ul>{s.refused.slice(0, 10).map((x, i) => <li key={i}>{x.text}<br /><b>{x.reason}</b></li>)}</ul>
          </>
        )}
      </>
    ),
  });
}

export default function WordingSettings({ Row }: { Row: SettingsRow }) {
  const [status, setStatus] = useState<WordingStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  useEffect(() => {
    call('GET').then(setStatus).catch(() => setStatus(null));
  }, []);

  const load = async (f?: File) => {
    if (!f) return;
    setBusy(true);
    try {
      const text = await f.text();
      try { JSON.parse(text); } catch { throw new Error('הקובץ אינו קובץ נוסחים. יש לבחור את הקובץ שהורד מעורך הנוסחים.'); }
      const s = await call('POST', text);
      setStatus(s);
      report(s);
    } catch (e) {
      showError(errorText(e));
    }
    setBusy(false);
  };

  const remove = () => Modal.confirm({
    title: 'לחזור לנוסח הרגיל?',
    content: 'כתבי תביעה ותצהירים חדשים יופקו בנוסח המקורי של התוכנה. התיקונים נשארים שמורים בעורך הנוסחים.',
    okText: 'חזור לנוסח הרגיל',
    cancelText: 'ביטול',
    onOk: async () => {
      try { setStatus(await call('DELETE')); message.success('הוחזר הנוסח הרגיל'); } catch (e) { showError(errorText(e)); }
    },
  });

  return (
    <>
      <Row
        title="עורך הנוסחים"
        help="העמוד שבו המנהל קורא ומתקן את נוסחי כתב התביעה. הוא נפתח בדפדפן, ורק בחשבון Claude של המנהל. תיקון שם נכנס לתוכנה רק אחרי טעינה."
      >
        <Button type="primary" icon={<EditOutlined />} href={WORDING_EDITOR} target="_blank" rel="noreferrer">פתח</Button>
      </Row>
      <Row
        title="טעינת נוסחים"
        help="בוחרים את הקובץ שהורד מעורך הנוסחים. הנוסחים חלים על כל מסמך שיופק מעכשיו, ובתיקייה משותפת על כל מחשבי המשרד. התיקונים עוברים גם לתצהיר עדות ראשית. החישובים והטקסט המשפטי אינם משתנים."
        value={status && (status.loaded ? `נטענו ${status.sentences} נוסחים, ${displayDate(status.loaded_at)}` : 'הנוסח הרגיל של התוכנה')}
      >
        <Space>
          {status && status.outdated.length > 0 && (
            <Button
              icon={<WarningOutlined />}
              onClick={() => Modal.info({ title: 'תיקונים שלא חלים', okText: 'הבנתי', width: 560, content: <Outdated texts={status.outdated} /> })}
            >
              תיקונים שלא חלים
            </Button>
          )}
          <Button icon={<UploadOutlined />} loading={busy} onClick={() => file.current?.click()}>טען קובץ</Button>
          {status?.loaded && <Button icon={<UndoOutlined />} onClick={remove}>חזור לנוסח הרגיל</Button>}
        </Space>
      </Row>
      <input
        ref={file}
        type="file"
        accept=".json"
        hidden
        aria-label="קובץ נוסחים"
        onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ''; }}
      />
    </>
  );
}
