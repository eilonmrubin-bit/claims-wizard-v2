/**
 * "יש עדכון מנסרין" (user, 21.12.2026): the staffer uploaded a newer version of a questionnaire
 * whose client is already in the wizard. Only the answers that changed or were added are shown,
 * each with a checkbox; only the approved ones change the client's form. Backend:
 * app/questionnaire_sync.py (changes, apply).
 */
import { useEffect, useState } from 'react';
import { Alert, Checkbox, Modal, Spin, message } from 'antd';
import { questionnaireInbox } from './questionnaireInbox';
import type { Change } from './questionnaireInbox';
import { NOT_DONE, errorText, showError } from '../app/notify';

interface Props {
  file: string | null;
  name: string;
  onClose: () => void;
  onApplied: (caseId: string) => void;
}

export default function QuestionnaireUpdate({ file, name, onClose, onApplied }: Props) {
  const [loaded, setLoaded] = useState<{ file: string; changes: Change[] } | { file: string; error: string } | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!file) return;
    questionnaireInbox.changes(file).then(
      (r) => { setLoaded({ file, changes: r.changes }); setChosen(r.changes.map((c) => c.id)); },
      (e: Error) => setLoaded({ file, error: e.message }),
    );
  }, [file]);

  const current = loaded && loaded.file === file ? loaded : null;
  const apply = async () => {
    if (!file) return;
    setBusy(true);
    try {
      const r = await questionnaireInbox.applyUpdate(file, chosen);
      message.success(chosen.length ? `עודכנו ${chosen.length} תשובות בטופס הלקוח.` : 'העדכון סומן כנבדק. הטופס לא השתנה.');
      onApplied(r.case_id);
    } catch (e) {
      showError(errorText(e, NOT_DONE));
    }
    setBusy(false);
  };

  return (
    <Modal
      open={!!file}
      title={`עדכון מהשאלון: ${name}`}
      onCancel={onClose}
      destroyOnClose
      width={640}
      okText="עדכן את הלקוח"
      cancelText="סגור"
      onOk={apply}
      okButtonProps={{ loading: busy, disabled: !current || 'error' in current }}
    >
      {!current && <Spin />}
      {current && 'error' in current && <Alert type="error" showIcon message={current.error} />}
      {current && 'changes' in current && (
        <>
          <p>
            אלה התשובות שהשתנו או נוספו מאז שהלקוח נקלט. מסמנים את מה שיעבור לטופס הלקוח. שאר הטופס, כולל מה שתיקנת בעצמך, לא משתנה.
          </p>
          {current.changes.length === 0 && <p>אין שינויים בתשובות.</p>}
          <ul className="questionnaire-changes">
            {current.changes.map((c) => (
              <li key={c.id}>
                <Checkbox
                  checked={chosen.includes(c.id)}
                  onChange={(e) => setChosen(e.target.checked ? [...chosen, c.id] : chosen.filter((x) => x !== c.id))}
                >
                  <b>{c.q}</b>
                  {c.added ? ' (חדש)' : ''}
                </Checkbox>
                <div className="questionnaire-change-values">
                  {!c.added && <span className="questionnaire-change-old">היה: {c.old}</span>}
                  <span>עכשיו: {c.new}</span>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </Modal>
  );
}
