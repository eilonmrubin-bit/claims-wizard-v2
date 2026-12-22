/**
 * "קליטה" tab: what an intake tool (e.g. the WhatsApp bot) collected from the client.
 * Display only: nothing here changes the form or the calculation.
 */
import type { ReactNode } from 'react';
import { HelpLabel } from '../../components/Help';
import { sectionHelp } from '../../helpTexts';
import { formatDate } from '../../results/format';
import QuestionnaireStatus from './QuestionnaireStatus';
import { hasQuestionnaire, readIntake, SOURCE_LABELS, topicLabel } from './intake';

const box = (bg: string, border: string) => ({
  background: bg, borderInlineStart: `4px solid ${border}`, borderRadius: 4, padding: '8px 12px', marginBottom: 8,
});

function Section({ title, empty, children }: { title: string; empty: string; children: ReactNode[] }) {
  return (
    <section style={{ marginBottom: 24 }}>
      <h3 style={{ marginBottom: 8 }}>{title}</h3>
      {children.length ? children : <p style={{ color: 'var(--c-text-2)' }}>{empty}</p>}
    </section>
  );
}

const Topic = ({ topic }: { topic?: string }) =>
  topic ? <b>{topicLabel(topic)}: </b> : null;

export default function IntakeTab({ intake, caseId, savedAt, onGo }: {
  intake: unknown;
  caseId: string | null;
  savedAt?: unknown;
  onGo?: (section: string) => void;
}) {
  const data = readIntake(intake);
  if (!data) return null;
  const collected = data.collected_at ? formatDate(data.collected_at.slice(0, 10)) : null;
  const source = data.source ? SOURCE_LABELS[data.source] ?? data.source : null;

  return (
    <div className="intake-tab" style={{ maxWidth: 860 }}>
      <p>
        <HelpLabel text="המידע נאסף מהלקוח לפני פתיחת הלקוח בתוכנה. הוא נשמר עם הלקוח ואינו משפיע על החישוב." help={sectionHelp.intake} />
      </p>
      {(source || collected) && (
        <p style={{ color: 'var(--c-text-2)' }}>
          {source && <>מקור: {source}. </>}
          {collected && <>תאריך האיסוף: {collected}</>}
        </p>
      )}

      {hasQuestionnaire(intake) && <QuestionnaireStatus caseId={caseId} savedAt={savedAt} onGo={onGo} />}

      <Section title="דגלים" empty="אין דגלים.">
        {data.flags.map((f, i) => {
          const red = f.severity === 'red';
          const yellow = f.severity === 'yellow';
          return (
            <div key={i} style={red ? box('var(--c-danger-bg)', 'var(--c-danger)') : yellow ? box('var(--c-warn-bg)', 'var(--c-warn)') : box('var(--c-surface)', 'var(--c-border)')}>
              <b>{red ? 'חוסם תביעה' : yellow ? 'לברר עם הלקוח' : 'לתשומת לב'}: </b>
              {f.text ?? f.type}
            </div>
          );
        })}
      </Section>

      <Section title="טענות לא מוכחות" empty="אין טענות לא מוכחות.">
        {data.unproven_claims.map((c, i) => (
          <div key={i} style={box('var(--c-surface)', 'var(--c-warn)')}>
            <Topic topic={c.topic} />{c.claim}
            {c.reason && <div style={{ color: 'var(--c-text-2)' }}>חסרה ראיה: {c.reason}</div>}
          </div>
        ))}
      </Section>

      <Section title="ראיות" empty="לא התקבלו ראיות.">
        {data.evidence.map((e, i) => (
          <div key={i} style={box('var(--c-surface)', 'var(--c-ok)')}>
            <Topic topic={e.topic} />{e.description ?? e.file_name}
            {(e.covers_from || e.covers_to) && (
              <div style={{ color: 'var(--c-text-2)' }}>
                התקופה שהראיה מכסה: {formatDate(e.covers_from ?? undefined)} עד {formatDate(e.covers_to ?? undefined)}
              </div>
            )}
            {e.file_name && e.description && (
              <div style={{ color: 'var(--c-text-2)' }}>קובץ: <span dir="ltr">{e.file_name}</span></div>
            )}
          </div>
        ))}
      </Section>

      {data.transcript_he_url && (
        <p>תמליל השיחה: <span dir="ltr">{data.transcript_he_url}</span></p>
      )}
    </div>
  );
}
