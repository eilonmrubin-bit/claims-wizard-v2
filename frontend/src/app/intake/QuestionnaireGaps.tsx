/**
 * "חסר בשאלון" in the "קליטה" tab (user, 21.12.2026): the questions the client's questionnaire
 * left unanswered, and the ones the lawyer already asked the staffer to complete, with
 * "בקשת השלמה מנסרין". Shown only for a client made from a questionnaire.
 */
import { useEffect, useState } from 'react';
import { Button } from 'antd';
import QuestionnaireAsk from '../../components/QuestionnaireAsk';
import { questionnaireInbox } from '../../components/questionnaireInbox';
import type { AskInfo } from '../../components/questionnaireInbox';

export default function QuestionnaireGaps({ caseId, name }: { caseId: string; name: string }) {
  const [info, setInfo] = useState<{ caseId: string; data: AskInfo | null } | null>(null);
  const [asking, setAsking] = useState(false);
  const [round, setRound] = useState(0);

  useEffect(() => {
    questionnaireInbox.askInfo(caseId).then((data) => setInfo({ caseId, data }), () => setInfo({ caseId, data: null }));
  }, [caseId, round]);

  const data = info && info.caseId === caseId ? info.data : null;
  if (!data) return null;
  const gaps = data.sections.flatMap((s) => s.items.filter((i) => i.marked).map((i) => ({ ...i, section: s.title })));
  return (
    <section style={{ marginBottom: 24 }}>
      <h3 style={{ marginBottom: 8 }}>חסר בשאלון</h3>
      {gaps.length === 0
        ? <p style={{ color: 'var(--c-text-2)' }}>כל שאלות החובה בשאלון נענו.</p>
        : (
          <ul>
            {gaps.map((g) => <li key={g.id}>{g.section}: {g.q}</li>)}
          </ul>
        )}
      <Button onClick={() => setAsking(true)}>בקשת השלמה מנסרין</Button>
      <QuestionnaireAsk
        caseId={asking ? caseId : null}
        name={name}
        onClose={() => { setAsking(false); setRound((r) => r + 1); }}
      />
    </section>
  );
}
