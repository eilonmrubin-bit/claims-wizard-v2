/** The words of the questionnaire status panel (QuestionnaireStatus.tsx). */
import type { CaseStatus } from '../../components/questionnaireInbox';

export const KIND_TITLES: Record<CaseStatus['items'][number]['kind'], string> = {
  blocking: 'חוסם תביעה',
  missing: 'שאלות חובה שלא נענו',
  bad_answer: 'תשובות שלא נכנסו לטופס, להזין ידנית',
};

const waited = (days: number | null) =>
  days === null || days === 0 ? '' : days === 1 ? ', יום אחד' : days === 2 ? ', יומיים' : `, ${days} ימים`;

export function statusLine(s: CaseStatus): string {
  switch (s.state) {
    case 'complete': return 'השאלון הושלם';
    case 'review': return s.open_flags === 1
      ? 'כל התשובות התקבלו. נשארה אזהרה אחת לטיפול'
      : `כל התשובות התקבלו. נשארו ${s.open_flags} אזהרות לטיפול`;
    case 'asleep': return s.asleep ? `השאלון מורדם אצל נסרין: ${s.asleep}` : 'השאלון מורדם אצל נסרין';
    case 'handover': return `השאלון הועבר להמשך אצל חנוך${waited(s.waiting_days)}`;
    default: return `השאלון ממתין להשלמה${waited(s.waiting_days)}`;
  }
}
