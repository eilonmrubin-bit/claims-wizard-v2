/**
 * Where the questionnaire of this client stands, at the top of the "קליטה" tab (user, 22.12.2026):
 * its state, how long it waits, and what is still open. Read only. The completion requests to the
 * staffer are made by the questionnaire project, not here.
 * Backend: GET /questionnaires/case-status (app/questionnaire_status.py).
 */
import { useEffect, useState } from 'react';
import { HelpLabel } from '../../components/Help';
import { questionnaireInbox } from '../../components/questionnaireInbox';
import type { CaseStatus } from '../../components/questionnaireInbox';
import { sectionHelp } from '../../helpTexts';
import { formatDate } from '../../results/format';
import { FORM_SECTIONS } from '../constants';
import { questionSection } from './questionSection';
import { KIND_TITLES, statusLine } from './statusText';

const KINDS = ['blocking', 'missing', 'bad_answer'] as const;

const sectionTitle = (key: string) => FORM_SECTIONS.find((s) => s.key === key)?.title;

/** `savedAt` changes with every save, so a detail filled in the form drops off the list */
export default function QuestionnaireStatus({ caseId, savedAt, onGo }: {
  caseId: string | null;
  savedAt?: unknown;
  /** Go to a form section (its key) */
  onGo?: (section: string) => void;
}) {
  const [status, setStatus] = useState<CaseStatus | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    const load = () => {
      if (!caseId) return;
      questionnaireInbox.caseStatus(caseId)
        .then((s) => { if (live) { setStatus(s); setFailed(false); } })
        .catch(() => { if (live) { setStatus(null); setFailed(true); } });
    };
    load();
    window.addEventListener('focus', load);      // the staffer may have saved new answers meanwhile
    return () => { live = false; window.removeEventListener('focus', load); };
  }, [caseId, savedAt]);

  if (!caseId || (!status && !failed)) return null;
  return (
    <section className={`q-status${status ? ` ${status.stale ? 'stale' : status.state}` : ''}`} aria-label="מצב השאלון">
      <h3><HelpLabel text="מצב השאלון" help={sectionHelp.questionnaire_status} /></h3>
      {!status ? <p>לא ניתן לקרוא את מצב השאלון.</p> : (
        <>
          <p className="q-status-line">{statusLine(status)}</p>
          {status.update && <p>נסרין שמרה תשובות חדשות. כדי להכניס אותן ללקוח: <b>לקוח חדש</b> › <b>יש עדכון מנסרין</b>.</p>}
          {KINDS.map((kind) => {
            const items = status.items.filter((i) => i.kind === kind);
            return items.length > 0 && (
              <div key={kind}>
                <h4>{KIND_TITLES[kind]}</h4>
                <ul>
                  {items.map((i, n) => {
                    const section = questionSection(i.question);
                    return (
                      <li key={n}>
                        <span dir="auto">{i.text}</span>
                        {section && onGo && (
                          <button type="button" className="q-status-go" onClick={() => onGo(section)}>לסעיף "{sectionTitle(section)}"</button>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
          <p className="q-status-note">
            {status.filled_at && <>השאלון נשמר לאחרונה ב-{formatDate(status.filled_at.slice(0, 10))}. </>}
            {!status.from_folder && 'קובץ השאלון לא נמצא בתיקיית השאלונים, ולכן המצב הוא לפי מה שנקלט ללקוח.'}
          </p>
        </>
      )}
    </section>
  );
}
