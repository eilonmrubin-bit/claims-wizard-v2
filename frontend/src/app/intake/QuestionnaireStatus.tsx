/**
 * Where the questionnaire of this client stands, at the top of the page "שאלון קליטה" (user, 22.12.2026):
 * its state, how long it waits, and what is still open. Beside each open item: a field that enters the
 * answer in the form, and an icon that opens its form section. The completion requests to the staffer are
 * made by the questionnaire project, not here.
 * Backend: app/questionnaire_status.py, app/questionnaire_answer.py.
 */
import { useEffect, useRef, useState } from 'react';
import { message, Tooltip } from 'antd';
import { FormOutlined } from '@ant-design/icons';
import { HelpLabel } from '../../components/Help';
import { questionnaireInbox } from '../../components/questionnaireInbox';
import type { CaseStatus } from '../../components/questionnaireInbox';
import { sectionHelp } from '../../helpTexts';
import { formatDate } from '../../results/format';
import type { SSOTInput } from '../../types';
import { FORM_SECTIONS } from '../constants';
import AnswerInput from './AnswerInput';
import { questionSection } from './questionSection';
import { KIND_TITLES, statusLine } from './statusText';
import { NOT_DONE, errorText, showError } from '../notify';

const KINDS = ['blocking', 'missing', 'bad_answer'] as const;
const sectionTitle = (key: string) => FORM_SECTIONS.find((s) => s.key === key)?.title;

export default function QuestionnaireStatus({ input, onGo, onAnswered }: {
  /** The client as it is in the form now, saved or not */
  input: SSOTInput;
  /** Go to a form section (its key) */
  onGo: (section: string) => void;
  /** The form with the answer entered; left out when the client is open for viewing only */
  onAnswered?: (next: SSOTInput) => void;
}) {
  const [status, setStatus] = useState<CaseStatus | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    const load = () => {
      questionnaireInbox.caseStatus(input)
        .then((s) => { if (live) { setStatus(s); setFailed(false); } })
        .catch(() => { if (live) { setStatus(null); setFailed(true); } });
    };
    load();
    window.addEventListener('focus', load);      // the staffer may have saved new answers meanwhile
    return () => { live = false; window.removeEventListener('focus', load); };
  }, [input]);

  // Answers are entered one after another, each on top of the one before it
  const latest = useRef(input);
  useEffect(() => { latest.current = input; }, [input]);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  if (!status && !failed) return null;
  const enter = (question: string, section: string | null) => (value: unknown) => {
    queue.current = queue.current.then(() => enterNow(question, section, value));
  };
  const enterNow = async (question: string, section: string | null, value: unknown) => {
    try {
      const next = (await questionnaireInbox.caseAnswer(latest.current, question, value)).input;
      latest.current = next;
      onAnswered?.(next);
      message.success(section ? `התשובה הוזנה בסעיף "${sectionTitle(section)}"` : 'התשובה הוזנה');
    } catch (e) {
      showError(errorText(e, NOT_DONE));
    }
  };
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
                  {items.map((i) => {
                    const section = questionSection(i.question);
                    const goLabel = section ? `פתיחת הסעיף "${sectionTitle(section)}" בטופס` : '';
                    return (
                      <li key={i.question}>
                        <span className="q-status-text" dir="auto">{i.text}</span>
                        {i.input && onAnswered && <AnswerInput spec={i.input} label={i.text} onEnter={enter(i.question, section)} />}
                        {section && (
                          <Tooltip title={goLabel}>
                            <button type="button" className="q-status-go" aria-label={goLabel} onClick={() => onGo(section)}><FormOutlined /></button>
                          </Tooltip>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
          {status.differences.length > 0 && (
            <div>
              <h4>הבדלים בין השאלון לטופס</h4>
              <ul>
                {status.differences.map((d) => (
                  <li key={d.label}>
                    <b>{d.label}</b>. בשאלון: <bdi>{d.questionnaire}</bdi>. בטופס: <bdi>{d.form}</bdi>.
                    <Tooltip title={`פתיחת הסעיף "${sectionTitle(d.section)}" בטופס`}>
                      <button type="button" className="q-status-go" aria-label={`פתיחת הסעיף "${sectionTitle(d.section)}" בטופס: ${d.label}`} onClick={() => onGo(d.section)}><FormOutlined /></button>
                    </Tooltip>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className="q-status-note">
            {status.filled_at && <>השאלון נשמר לאחרונה ב-{formatDate(status.filled_at.slice(0, 10))}. </>}
            {!status.from_folder && 'קובץ השאלון לא נמצא בתיקיית השאלונים, ולכן המצב הוא לפי מה שנקלט ללקוח.'}
          </p>
        </>
      )}
    </section>
  );
}
