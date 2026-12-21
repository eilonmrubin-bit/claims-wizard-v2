/**
 * "בקשת השלמה מנסרין" (user, 21.12.2026): the lawyer marks the questions the staffer should
 * complete with the client. The request is kept on the client and in the status file in the
 * client's Drive folder, and WhatsApp opens to the staffer with the list (her questionnaire file
 * reads the message and marks the questions). Backend: app/questionnaire_sync.py (ask).
 */
import { useEffect, useState } from 'react';
import { Alert, Button, Checkbox, Collapse, Input, Modal, Spin, message } from 'antd';
import { questionnaireInbox } from './questionnaireInbox';
import type { AskInfo, SendSettings } from './questionnaireInbox';

interface Props {
  caseId: string | null;
  name: string;
  onClose: () => void;
}

export default function QuestionnaireAsk({ caseId, name, onClose }: Props) {
  const [info, setInfo] = useState<{ caseId: string; data: AskInfo } | { caseId: string; error: string } | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [note, setNote] = useState('');
  const [office, setOffice] = useState<SendSettings['send']>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!caseId) return;
    questionnaireInbox.askInfo(caseId).then((data) => {
      setInfo({ caseId, data });
      setChosen(data.sections.flatMap((s) => s.items.filter((i) => i.marked).map((i) => i.id)));
      setNote(data.note);
    }, (e: Error) => setInfo({ caseId, error: e.message }));
    questionnaireInbox.sendSettings().then((s) => setOffice(s.send), () => setOffice([]));
  }, [caseId]);

  const current = info && info.caseId === caseId ? info : null;
  const send = async (to: string) => {
    if (!caseId) return;
    setBusy(true);
    try {
      await questionnaireInbox.ask({ case_id: caseId, ids: chosen, note, to });
      message.success('הבקשה נשמרה בלקוח ובקובץ הסטטוס בדרייב, והוואטסאפ נפתח.');
      onClose();
    } catch (e) {
      message.error((e as Error).message);
    }
    setBusy(false);
  };

  return (
    <Modal open={!!caseId} title={`בקשת השלמה: ${name}`} onCancel={onClose} destroyOnClose width={640} footer={null}>
      {!current && <Spin />}
      {current && 'error' in current && <Alert type="error" showIcon message={current.error} />}
      {current && 'data' in current && (
        <>
          <p>מסמנים את השאלות שנסרין תשלים עם הלקוח. שאלות שחסרות בשאלון כבר מסומנות.</p>
          <Collapse
            size="small"
            defaultActiveKey={current.data.sections.filter((s) => s.items.some((i) => i.marked)).map((s) => s.title)}
            items={current.data.sections.map((s) => ({
              key: s.title,
              label: `${s.title}${s.items.some((i) => chosen.includes(i.id)) ? ` (${s.items.filter((i) => chosen.includes(i.id)).length})` : ''}`,
              children: (
                <ul className="questionnaire-changes">
                  {s.items.map((i) => (
                    <li key={i.id}>
                      <Checkbox
                        checked={chosen.includes(i.id)}
                        onChange={(e) => setChosen(e.target.checked ? [...chosen, i.id] : chosen.filter((x) => x !== i.id))}
                      >
                        {i.q}
                      </Checkbox>
                      <span className="questionnaire-change-old">{i.answer || 'לא נענתה'}</span>
                    </li>
                  ))}
                </ul>
              ),
            }))}
          />
          <Input.TextArea
            style={{ marginTop: 12 }}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="הערה לנסרין (לא חובה)"
            autoSize={{ minRows: 2, maxRows: 5 }}
            aria-label="הערה לנסרין"
          />
          <div className="questionnaire-send-row">
            {office.map((o) => (
              <Button key={o.to} type="primary" loading={busy} disabled={!chosen.length && !note.trim()} onClick={() => send(o.to)}>
                שליחה בוואטסאפ ל{o.he || o.ar}
              </Button>
            ))}
            <Button loading={busy} disabled={!chosen.length && !note.trim()} onClick={() => send('')}>
              שמירה בלי וואטסאפ
            </Button>
          </div>
          {office.length === 0 && (
            <p className="questionnaire-inbox-meta">מספרי הוואטסאפ של המשרד מוזנים בחלון "שליחת שאלון ללקוח".</p>
          )}
        </>
      )}
    </Modal>
  );
}
