/**
 * "הרדמה": put a questionnaire (and the client taken in from it) to sleep until the client brings
 * what is missing, e.g. the defendant's identity. New answers in the Drive file wake it by itself.
 * Backend: app/questionnaire_waiting.py. The parent gives a new key per file (fresh fields).
 */
import { useState } from 'react';
import { Button, Input, Modal, Tag } from 'antd';
import { questionnaireInbox } from './questionnaireInbox';

const REASONS = ['זיהוי הנתבע (ח"פ או ת"ז)', 'תלושי שכר ומסמכים', 'תאריכי העבודה', 'הלקוח לא זמין'];

export default function QuestionnaireSleep({ file, name, onClose }: { file: string | null; name: string; onClose: (changed: boolean) => void }) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const save = async () => {
    if (!file) return;
    setBusy(true);
    try {
      await questionnaireInbox.sleep(file, reason);
      onClose(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'הפעולה נכשלה');
    }
    setBusy(false);
  };

  return (
    <Modal
      open={file !== null}
      title={`הרדמת השאלון של ${name}`}
      onCancel={() => onClose(false)}
      destroyOnClose
      footer={[
        <Button key="cancel" onClick={() => onClose(false)}>ביטול</Button>,
        <Button key="ok" type="primary" loading={busy} onClick={save}>הרדמה</Button>,
      ]}
    >
      <p>השאלון עובר לרשימת "מורדמים" ולא מופיע בין הממתינים. כשנסרין תעלה לדרייב שאלון עם תשובות חדשות, הוא יתעורר לבד.</p>
      <p>למה מחכים?</p>
      <p className="questionnaire-sleep-reasons">
        {REASONS.map((r) => (
          <Tag.CheckableTag key={r} checked={reason === r} onChange={() => setReason(r)}>{r}</Tag.CheckableTag>
        ))}
      </p>
      <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} aria-label="למה מחכים" placeholder="או כתבו בעצמכם" />
      {error && <p className="questionnaire-inbox-error">{error}</p>}
    </Modal>
  );
}
