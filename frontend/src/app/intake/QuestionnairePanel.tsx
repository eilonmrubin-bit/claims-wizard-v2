/**
 * The questionnaire a client was opened from, in Hebrew, beside the form (user, 21.12.2026: the
 * lawyer sees the questionnaire on the left all through filling in, e.g. to check a mixed answer).
 * The part matching the form section on screen is highlighted; open (free-text) and mixed answers
 * (a range, "sometimes", "about") are yellow, for attention (user, 21.12.2026). It folds to a narrow strip.
 * Backend: GET /questionnaires/case-summary (the client's intake.questionnaire snapshot).
 */
import { useEffect, useRef, useState } from 'react';
import { questionnaireInbox } from '../../components/questionnaireInbox';
import type { InboxSummary } from '../../components/questionnaireInbox';

// form section (app/constants FORM_SECTIONS) → questionnaire section (questionnaire_format.json)
const MATCH: Record<string, string> = {
  case: 'personal', personal: 'personal', defendant: 'employer', employment: 'period', seniority: 'period',
  patterns: 'hours', salary: 'salary', settings: 'travel', toggles: 'documents', deductions: 'documents',
  claim_document: 'documents',
};
const FOLD_KEY = 'cw-questionnaire-panel-folded';

export default function QuestionnairePanel({ caseId }: { caseId: string | null }) {
  const [data, setData] = useState<InboxSummary | null>(null);
  const [folded, setFolded] = useState(() => localStorage.getItem(FOLD_KEY) === '1');
  const [current, setCurrent] = useState<string>('personal');
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let live = true;
    if (caseId) questionnaireInbox.caseSummary(caseId).then((d) => { if (live) setData(d); }).catch(() => { if (live) setData(null); });
    return () => { live = false; };
  }, [caseId]);

  // the form section nearest the top of the screen
  useEffect(() => {
    if (!data) return undefined;
    const sections = Object.keys(MATCH)
      .map((key) => [key, document.querySelector(`.form-section-${key}`)] as const)
      .filter((x): x is readonly [string, Element] => !!x[1]);
    const seen = new Map<string, number>();
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        const key = sections.find(([, el]) => el === e.target)?.[0];
        if (key) { if (e.isIntersecting) seen.set(key, e.boundingClientRect.top); else seen.delete(key); }
      });
      const top = [...seen.entries()].sort((a, b) => a[1] - b[1])[0];
      if (top) setCurrent(MATCH[top[0]]);
    }, { rootMargin: '-80px 0px -50% 0px' });
    sections.forEach(([, el]) => observer.observe(el));
    return () => observer.disconnect();
  }, [data]);

  useEffect(() => {
    box.current?.querySelector(`[data-q="${current}"]`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [current]);

  if (!data) return null;
  const toggle = () => {
    localStorage.setItem(FOLD_KEY, folded ? '0' : '1');
    setFolded(!folded);
  };
  if (folded) {
    return (
      <button type="button" className="q-panel q-panel-folded" onClick={toggle} title="פתיחת השאלון">
        השאלון
      </button>
    );
  }
  return (
    <aside className="q-panel" aria-label="השאלון של הלקוח" ref={box}>
      <div className="q-panel-head">
        <b>השאלון{data.name ? ` של ${data.name}` : ''}</b>
        <button type="button" className="q-panel-fold" onClick={toggle}>צמצום</button>
      </div>
      <p className="q-panel-note"><span className="q-panel-key" /> תשובה פתוחה או מעורבת (טווח, "לפעמים", "בערך"): לבדוק מה נכנס לטופס.</p>
      {data.to_translate > 0 && <p className="q-panel-note">{data.to_translate} תשובות בערבית מסומנות "לתרגום".</p>}
      {data.sections.map((s) => (
        <section key={s.id ?? s.title} data-q={s.id} className={s.id === current ? 'q-panel-sec current' : 'q-panel-sec'}>
          <h4>{s.title}</h4>
          {s.rows.map((r, n) => (
            <div key={n} className={`q-panel-row${r.arabic ? ' arabic' : ''}${r.open || r.mixed ? ' attention' : ''}`} title={r.mixed ? 'תשובה מעורבת: טווח, "לפעמים" או "בערך"' : r.open ? 'תשובה פתוחה, במילים של הלקוח' : undefined}>
              <span className="q">{r.q}:</span> <span className="a" dir="auto">{r.a}</span>
              {r.arabic && <span className="questionnaire-inbox-handover">בערבית, לתרגום</span>}
            </div>
          ))}
        </section>
      ))}
    </aside>
  );
}
