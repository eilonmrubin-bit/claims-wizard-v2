/**
 * "שאלונים חדשים": the questionnaires clients filled, read from the office Drive folder that
 * Google Drive for desktop keeps on this computer, minus those already saved as clients in the
 * wizard or found in היכל המשפט.
 * A questionnaire can also be pasted by hand. Backend: app/questionnaire_inbox.py and
 * app/questionnaire_import.py. The folder is set in Settings › מאגר.
 */
import { useEffect, useState } from 'react';
import { Badge, Button, Collapse, Empty, Input, Modal } from 'antd';
import { FormOutlined } from '@ant-design/icons';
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

export default function QuestionnaireImport({ onOpen }: { onOpen: (caseId: string) => void }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<InboxItem[]>([]);
  const [folderSet, setFolderSet] = useState(true);
  const [folderFound, setFolderFound] = useState(true);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [viewing, setViewing] = useState<string | null>(null);
  // the office questionnaire window: a new one (text null) or one to continue
  const [sending, setSending] = useState(false);
  const [filling, setFilling] = useState<{ text: string | null; title: string } | null>(null);

  const load = () => questionnaireInbox.list().then((r) => {
    setFolderSet(!!r.path);
    setFolderFound(r.exists);
    setItems(r.items);
  }).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  useEffect(() => { if (open) load(); }, [open]);

  const fresh = items.filter((i) => !i.in_wizard && !i.in_lawpalace);
  const inLawPalace = items.filter((i) => !i.in_wizard && i.in_lawpalace).length;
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
      setFilling({ text: await questionnaireInbox.fileText(item.file), title: `שאלון קליטה: ${item.name}` });
    } catch {
      setFilling(null);
    }
    setBusy(null);
  };
  const finished = (content: string) => {
    setFilling(null);
    importCase({ content }, done);
  };

  return (
    <>
      <Badge count={fresh.length} size="small" offset={[6, 0]}>
        <Button icon={<FormOutlined />} onClick={() => setOpen(true)}>
          שאלונים חדשים
        </Button>
      </Badge>
      <Modal
        open={open}
        title={<HelpLabel text="שאלונים חדשים" help={sectionHelp.questionnaire} />}
        footer={null}
        onCancel={() => setOpen(false)}
        destroyOnClose
        width={560}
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
        {!folderSet && <p>תיקיית השאלונים בדרייב עוד לא הוגדרה. מגדירים אותה בהגדרות, בפרק מאגר.</p>}
        {folderSet && !folderFound && <p>תיקיית השאלונים לא נמצאת במחשב. יש לבדוק ש-Google Drive פועל.</p>}
        {folderSet && folderFound && (fresh.length === 0
          ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="אין שאלונים חדשים. כל השאלונים שבתיקייה כבר נקלטו או שהלקוח כבר קיים בהיכל המשפט." />
          : (
            <ul className="questionnaire-inbox">
              {fresh.map((i) => (
                <li key={i.file}>
                  <span className="questionnaire-inbox-name">{i.name}</span>
                  {i.handover && <span className="questionnaire-inbox-handover">להמשך אצל חנוך</span>}
                  <span className="questionnaire-inbox-meta">
                    {i.id_number ? `ת"ז ${i.id_number}. ` : ''}מולא ב-{shownDate(i)}{i.staff ? '. הושלם במשרד' : ''}
                    {i.missing > 0 ? `. חסרות ${i.missing} תשובות` : ''}
                  </span>
                  <Button onClick={() => setViewing(i.file)}>סיכום בעברית</Button>
                  <Button loading={busy === `resume:${i.file}`} onClick={() => resume(i)}>המשך מילוי</Button>
                  <Button type="primary" loading={busy === i.file} onClick={() => take(i.file, { file: i.file })}>
                    קליטה
                  </Button>
                </li>
              ))}
            </ul>
          ))}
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
