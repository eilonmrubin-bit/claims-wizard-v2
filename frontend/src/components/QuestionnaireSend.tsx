/**
 * "שליחת שאלון ללקוח" (user, 21.12.2026): the user types the client's phone, and WhatsApp opens a
 * chat with the client and an Arabic message that explains what to do. With a web address for the
 * questionnaire the message carries the link; otherwise the wizard prepares the questionnaire
 * file and shows it in its folder, to drag into the chat. Backend: app/questionnaire_send.py.
 * The office numbers are kept only in this computer's settings.
 */
import { useEffect, useState } from 'react';
import { Alert, Button, Collapse, Input, Modal, message } from 'antd';
import { questionnaireInbox } from './questionnaireInbox';
import type { SendSettings } from './questionnaireInbox';

const EMPTY_ROWS = 2;

export default function QuestionnaireSend({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [phone, setPhone] = useState('');
  const [settings, setSettings] = useState<SendSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<{ file: string; link: string } | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    questionnaireInbox.sendSettings().then(setSettings, () => setSettings({ send: [], page_url: '' }));
  }, [open]);

  const rows = settings ? [...settings.send, ...Array(Math.max(0, EMPTY_ROWS - settings.send.length)).fill({ to: '', ar: '' })] : [];
  const setRow = (i: number, key: 'to' | 'ar', value: string) => {
    if (!settings) return;
    const next = rows.map((r, n) => (n === i ? { ...r, [key]: value } : r));
    setSettings({ ...settings, send: next });
  };
  const saveSettings = async () => {
    if (!settings) return false;
    try {
      setSettings(await questionnaireInbox.saveSendSettings({ ...settings, send: rows.filter((r) => r.to.trim()) }));
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  };
  const send = async () => {
    setError('');
    setBusy(true);
    if (await saveSettings()) {
      try {
        const r = await questionnaireInbox.send(phone);
        setSent(r);
        message.success('הוואטסאפ נפתח מול הלקוח.');
      } catch (e) {
        setError((e as Error).message);
      }
    }
    setBusy(false);
  };
  const close = () => {
    setSent(null);
    setError('');
    setPhone('');
    onClose();
  };
  const needsNumbers = !!settings && settings.send.length === 0;

  return (
    <Modal open={open} title="שליחת שאלון ללקוח" footer={null} onCancel={close} destroyOnClose width={520}>
      <p>מקלידים את הטלפון של הלקוח ולוחצים "פתיחת וואטסאפ". הוואטסאפ נפתח מול הלקוח עם הודעת הסבר בערבית.</p>
      <div className="questionnaire-send-row">
        <Input
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="הטלפון של הלקוח, למשל 059-1234567"
          dir="ltr"
          aria-label="הטלפון של הלקוח"
          onPressEnter={send}
        />
        <Button type="primary" loading={busy} disabled={!phone.trim()} onClick={send}>
          פתיחת וואטסאפ
        </Button>
      </div>
      {error && <Alert type="error" showIcon message={error} style={{ marginTop: 8 }} />}
      {sent && !sent.link && (
        <Alert
          type="info"
          showIcon
          style={{ marginTop: 8 }}
          message="נפתחה גם התיקייה עם קובץ השאלון. גוררים את הקובץ לשיחה בוואטסאפ ושולחים."
        />
      )}
      {settings && (
        <Collapse
          ghost
          defaultActiveKey={needsNumbers ? ['office'] : []}
          items={[{
            key: 'office',
            label: 'מספרי הוואטסאפ של המשרד',
            children: (
              <>
                <p className="questionnaire-inbox-meta">
                  בסוף השאלון הלקוח שולח את התשובות למספרים האלה, כפתור לכל מספר. השם מופיע ללקוח על הכפתור, ולכן כדאי לכתוב אותו בערבית.
                  טלפון שמתחיל ב-059 או ב-056 נשמר עם הקידומת 970, וכל טלפון אחר שמתחיל ב-0 נשמר עם 972.
                </p>
                {rows.map((r, i) => (
                  <div className="questionnaire-send-row" key={i}>
                    <Input value={r.to} onChange={(e) => setRow(i, 'to', e.target.value)} placeholder="מספר" dir="ltr" aria-label={`מספר ${i + 1}`} />
                    <Input value={r.ar} onChange={(e) => setRow(i, 'ar', e.target.value)} placeholder="שם בערבית, למשל نسرين" aria-label={`שם ${i + 1}`} />
                  </div>
                ))}
                <p className="questionnaire-inbox-meta" style={{ marginTop: 12 }}>
                  כתובת השאלון באינטרנט, אם השאלון פורסם כדף. כשהיא ריקה, האשף מכין קובץ לשליחה.
                </p>
                <Input
                  value={settings.page_url}
                  onChange={(e) => setSettings({ ...settings, page_url: e.target.value })}
                  placeholder="https://..."
                  dir="ltr"
                  aria-label="כתובת השאלון באינטרנט"
                />
                <Button style={{ marginTop: 8 }} onClick={() => saveSettings().then((ok) => ok && message.success('נשמר.'))}>
                  שמירה
                </Button>
              </>
            ),
          }]}
        />
      )}
    </Modal>
  );
}
