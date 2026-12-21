/**
 * "שאלונים חדשים": the questionnaires clients filled, read from the office Drive folder that
 * Google Drive for desktop keeps on this computer, minus those already saved as clients in the
 * wizard or found in היכל המשפט.
 * A questionnaire can also be pasted by hand. Backend: app/questionnaire_inbox.py and
 * app/questionnaire_import.py. The folder is set in Settings › מאגר.
 * Clients already taken in from a questionnaire are listed too: with "יש עדכון מנסרין" when the
 * staffer uploaded newer answers, and "בקשת השלמה" (app/questionnaire_sync.py).
 * New questionnaires are split (app/questionnaire_waiting.py): ready to prepare (oldest first =
 * the recommended order), waiting for completion (long waits marked), and asleep until the client
 * brings what is missing.
 * variant "home": a home-screen card (שאלונים); "shelf": the button on the tool shelf's קליטת לקוחות card.
 */
import { useEffect, useState } from 'react';
import { Badge, Button, Collapse, Empty, Input, Modal } from 'antd';
import { FormOutlined } from '@ant-design/icons';
import QuestionnaireUpdate from './QuestionnaireUpdate';
import QuestionnaireAsk from './QuestionnaireAsk';
import QuestionnaireSleep from './QuestionnaireSleep';
import { importCase } from '../app/caseTransfer';
import { HelpLabel } from './Help';
import { sectionHelp } from '../helpTexts';
import { questionnaireInbox } from './questionnaireInbox';
import QuestionnaireSummary from './QuestionnaireSummary';
import QuestionnaireForm from './QuestionnaireForm';
import QuestionnaireSend from './QuestionnaireSend';
import type { InboxItem } from './questionnaireInbox';

const shownDate = (item: InboxItem) =>
  new Date(item.filled_at || item.modified * 1000).toLocaleDateString('he-IL', { day: '2-digit', month: '2-digit', year: 'numeric' }).replace(/\//g, '.');

const waitText = (days: number) => (days === 0 ? 'מהיום' : days === 1 ? 'יום אחד' : `${days} ימים`);

export default function QuestionnaireImport({ onOpen, variant = 'button' }: { onOpen: (caseId: string) => void; variant?: 'button' | 'home' | 'shelf' }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<InboxItem[]>([]);
  const [folderSet, setFolderSet] = useState(true);
  const [folderFound, setFolderFound] = useState(true);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  // the office questionnaire window: a new one (text null) or one to continue
  const [sending, setSending] = useState(false);
  const [filling, setFilling] = useState<{ text: string | null; title: string; file?: string } | null>(null);
  const [updating, setUpdating] = useState<InboxItem | null>(null);
  const [asking, setAsking] = useState<InboxItem | null>(null);
  const [sleeping, setSleeping] = useState<InboxItem | null>(null);

  const load = () => questionnaireInbox.list().then((r) => {
    setFolderSet(!!r.path);
    setFolderFound(r.exists);
    setItems(r.items);
  }).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  useEffect(() => { if (open) load(); }, [open]);

  const fresh = items.filter((i) => !i.in_wizard && !i.in_lawpalace);
  const inLawPalace = items.filter((i) => !i.in_wizard && i.in_lawpalace).length;
  const updates = items.filter((i) => i.in_wizard && i.update);
  const taken = items.filter((i) => i.in_wizard && !i.update && i.from_questionnaire && i.case_id);
  const byWait = (a: InboxItem, b: InboxItem) => b.waiting_days - a.waiting_days;
  const ready = fresh.filter((i) => i.ready && !i.asleep).sort(byWait);
  const pending = fresh.filter((i) => !i.ready && !i.asleep)
    .sort((a, b) => Number(b.woke) - Number(a.woke) || Number(b.stale) - Number(a.stale) || byWait(a, b));
  const asleep = [...fresh, ...taken].filter((i) => i.asleep);
  const awakeTaken = taken.filter((i) => !i.asleep);
  const stale = pending.filter((i) => i.stale).length;
  const waiting = ready.length + updates.length;
  const done = (caseId: string) => {
    setOpen(false);
    setText('');
    onOpen(caseId);
  };
  const take = async (key: string, source: { file: string } | { content: string }) => {
    setBusy(key);
    await importCase(source, done);
    setBusy(null);
  };
  const resume = async (item: InboxItem) => {
    setBusy(`resume:${item.file}`);
    try {
      setFilling({ text: await questionnaireInbox.fileText(item.file), title: `שאלון קליטה: ${item.name}`, file: item.file });
    } catch {
      setFilling(null);
    }
    setBusy(null);
  };
  const finished = (content: string) => {
    const file = filling?.file;
    setFilling(null);
    importCase(file ? { content, questionnaire_file: file } : { content }, done);
  };

  return (
    <>
      {variant === 'home' ? (
        <button type="button" className="home-action" onClick={() => setOpen(true)}>
          <Badge count={waiting} size="small" offset={[8, 0]}><FormOutlined /></Badge>
          <span className="home-action-title">שאלונים</span>
          {stale > 0 && <span className="home-action-alert">{stale === 1 ? 'שאלון אחד ממתין זמן רב' : `${stale} ממתינים זמן רב`}</span>}
        </button>
      ) : variant === 'shelf' ? (
        <span className="shelf-questionnaires">
          <Badge count={waiting} size="small" offset={[6, 0]}>
            <Button icon={<FormOutlined />} onClick={() => setOpen(true)}>שאלונים</Button>
          </Badge>
          {stale > 0 && <span className="home-action-alert">{stale === 1 ? 'שאלון אחד ממתין זמן רב' : `${stale} ממתינים זמן רב`}</span>}
        </span>
      ) : (
        <Badge count={waiting} size="small" offset={[6, 0]} title={stale ? `${stale} ממתינים זמן רב` : undefined}>
          <Button icon={<FormOutlined />} onClick={() => setOpen(true)}>
            שאלונים חדשים
          </Button>
        </Badge>
      )}
      <Modal
        open={open}
        title={<HelpLabel text="שאלונים חדשים" help={sectionHelp.questionnaire} />}
        footer={null}
        onCancel={() => setOpen(false)}
        destroyOnClose
        width={720}
      >
        <p className="questionnaire-inbox-new">
          <Button type="primary" onClick={() => setSending(true)}>
            שליחת שאלון ללקוח
          </Button>
          <Button onClick={() => setFilling({ text: null, title: 'שאלון קליטה במשרד' })}>
            שאלון במשרד
          </Button>
          <span className="questionnaire-inbox-meta">שולחים ללקוח בוואטסאפ, או ממלאים כאן עם הלקוח ובסוף "קליטה לאשף".</span>
        </p>
        <p className="questionnaire-inbox-meta">"קליטה" פותחת לבד לקוח חדש בשם שבשאלון, עם כל התשובות. אין צורך לפתוח לקוח קודם.</p>
        {!folderSet && <p>תיקיית השאלונים בדרייב עוד לא הוגדרה. מגדירים אותה בהגדרות, בפרק מאגר.</p>}
        {folderSet && !folderFound && <p>תיקיית השאלונים לא נמצאת במחשב. יש לבדוק ש-Google Drive פועל.</p>}
        {folderSet && folderFound && fresh.length === 0 && (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="אין שאלונים חדשים. כל השאלונים שבתיקייה כבר נקלטו או שהלקוח כבר קיים בהיכל המשפט." />
        )}
        {ready.length > 0 && (
          <>
            <h4 className="questionnaire-inbox-heading">מוכנים להכנה ({ready.length})</h4>
            <p className="questionnaire-inbox-meta">אין בהם תשובות חסרות ואין דגל אדום. מומלץ להכין לפי הסדר: מי שממתין הכי הרבה זמן ראשון.</p>
            <ul className="questionnaire-inbox">
              {ready.map((i, n) => (
                <li key={i.file}>
                  <span className="questionnaire-inbox-name">{i.name}</span>
                  {n === 0 && ready.length > 1 && <span className="questionnaire-inbox-ready">מומלץ ראשון</span>}
                  <span className="questionnaire-inbox-meta">
                    {i.id_number ? `ת"ז ${i.id_number}. ` : ''}הושלם ב-{shownDate(i)}. ממתין {waitText(i.waiting_days)}
                  </span>
                  <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                  <Button type="primary" loading={busy === i.file} onClick={() => take(i.file, { file: i.file })}>
                    קליטה
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
        {pending.length > 0 && (
          <>
            <h4 className="questionnaire-inbox-heading">ממתינים להשלמה ({pending.length})</h4>
            <ul className="questionnaire-inbox">
              {pending.map((i) => (
                <li key={i.file}>
                  <span className="questionnaire-inbox-name">{i.name}</span>
                  {i.handover && <span className="questionnaire-inbox-handover">להמשך אצל חנוך</span>}
                  {i.woke && <span className="questionnaire-inbox-ready">התעורר: נוספו תשובות</span>}
                  {i.stale && <span className="questionnaire-inbox-stale">ממתין {waitText(i.waiting_days)}</span>}
                  <span className="questionnaire-inbox-meta">
                    {i.id_number ? `ת"ז ${i.id_number}. ` : ''}מולא ב-{shownDate(i)}{i.staff ? '. הושלם במשרד' : ''}
                    {i.missing > 0 ? `. חסרות ${i.missing} תשובות` : ''}
                  </span>
                  {i.blocking.length > 0 && (
                    <span className="questionnaire-inbox-stale" title={i.blocking.join(' ')}>
                      {i.blocking.length === 1 ? 'דגל אדום' : `${i.blocking.length} דגלים אדומים`}
                    </span>
                  )}
                  <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                  <Button loading={busy === `resume:${i.file}`} onClick={() => resume(i)}>המשך מילוי</Button>
                  <Button onClick={() => setSleeping(i)}>הרדמה</Button>
                  <Button type="primary" loading={busy === i.file} onClick={() => take(i.file, { file: i.file })}>
                    קליטה
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
        {updates.length > 0 && (
          <>
            <h4 className="questionnaire-inbox-heading">יש עדכון מנסרין</h4>
            <ul className="questionnaire-inbox">
              {updates.map((i) => (
                <li key={i.file}>
                  <span className="questionnaire-inbox-name">{i.name}</span>
                  <span className="questionnaire-inbox-meta">עודכן ב-{shownDate(i)}{i.missing > 0 ? `. חסרות ${i.missing} תשובות` : ''}</span>
                  <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                  <Button type="primary" onClick={() => setUpdating(i)}>הצגת השינויים</Button>
                </li>
              ))}
            </ul>
          </>
        )}
        {asleep.length > 0 && (
          <Collapse
            ghost
            items={[{
              key: 'asleep',
              label: `מורדמים (${asleep.length})`,
              children: (
                <ul className="questionnaire-inbox">
                  {asleep.map((i) => (
                    <li key={i.file}>
                      <span className="questionnaire-inbox-name">{i.name}</span>
                      <span className="questionnaire-inbox-meta">
                        {i.asleep?.by === 'staff' ? 'נסרין הרדימה' : 'הורדם'}{i.asleep?.at ? ` ב-${i.asleep.at.split('-').reverse().join('.')}` : ''}
                        {i.asleep?.reason ? `. מחכים ל: ${i.asleep.reason}` : ''}{i.in_wizard ? '. כבר נקלט לאשף' : ''}
                      </span>
                      <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                      {i.asleep?.by === 'wizard' && (
                        <Button onClick={() => questionnaireInbox.wake(i.file).then(load)}>הערה מהשינה</Button>
                      )}
                    </li>
                  ))}
                </ul>
              ),
            }]}
          />
        )}
        {awakeTaken.length > 0 && (
          <Collapse
            ghost
            items={[{
              key: 'taken',
              label: `נקלטו לאשף (${awakeTaken.length})`,
              children: (
                <ul className="questionnaire-inbox">
                  {awakeTaken.map((i) => (
                    <li key={i.file}>
                      <span className="questionnaire-inbox-name">{i.name}</span>
                      <span className="questionnaire-inbox-meta">
                        {i.missing > 0 ? `חסרות ${i.missing} תשובות. ` : ''}{i.asked > 0 ? `ביקשת מנסרין להשלים ${i.asked}.` : ''}
                      </span>
                      <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                      <Button onClick={() => setAsking(i)}>בקשת השלמה מנסרין</Button>
                      <Button onClick={() => setSleeping(i)}>הרדמה</Button>
                      <Button onClick={() => i.case_id && done(i.case_id)}>פתיחת הלקוח</Button>
                    </li>
                  ))}
                </ul>
              ),
            }]}
          />
        )}
        {folderSet && folderFound && inLawPalace > 0 && (
          <p className="questionnaire-inbox-meta">
            {inLawPalace === 1 ? 'שאלון אחד לא מוצג' : `${inLawPalace} שאלונים לא מוצגים`}, כי הלקוח כבר קיים בהיכל המשפט.
          </p>
        )}
        <Collapse
          ghost
          items={[{
            key: 'paste',
            label: 'הדבקת שאלון ידנית',
            children: (
              <>
                <p>מעתיקים את כל תוכן קובץ השאלון ומדביקים אותו כאן.</p>
                <Input.TextArea
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  autoSize={{ minRows: 5, maxRows: 12 }}
                  aria-label="תוכן השאלון"
                />
                <Button
                  style={{ marginTop: 8 }}
                  disabled={!text.includes('#שאלון:')}
                  loading={busy === 'paste'}
                  onClick={() => take('paste', { content: text })}
                >
                  קליטה
                </Button>
              </>
            ),
          }]}
        />
      </Modal>
      <QuestionnaireSummary file={viewing} onClose={() => setViewing(null)} />
      <QuestionnaireSend open={sending} onClose={() => setSending(false)} />
      <QuestionnaireUpdate
        file={updating?.file ?? null}
        name={updating?.name ?? ''}
        onClose={() => setUpdating(null)}
        onApplied={(caseId) => { setUpdating(null); load(); done(caseId); }}
      />
      <QuestionnaireSleep
        key={sleeping?.file ?? 'none'}
        file={sleeping?.file ?? null}
        name={sleeping?.name ?? ''}
        onClose={(changed) => { setSleeping(null); if (changed) load(); }}
      />
      <QuestionnaireAsk caseId={asking?.case_id ?? null} name={asking?.name ?? ''} onClose={() => { setAsking(null); load(); }} />
      <QuestionnaireForm
        open={filling !== null}
        text={filling?.text ?? null}
        title={filling?.title ?? ''}
        onClose={() => setFilling(null)}
        onImport={finished}
      />
    </>
  );
}
