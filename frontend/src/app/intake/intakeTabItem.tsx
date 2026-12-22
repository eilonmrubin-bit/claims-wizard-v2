/** The "קליטה" tab of the editor, present only when the case carries intake data. A client opened from the
 * questionnaire has "שאלון קליטה" in the toolbar instead (user, 22.12.2026) */
import IntakeTab from './IntakeTab';
import { hasQuestionnaire, readIntake, redFlagCount } from './intake';

export function intakeTabItem(intake: unknown) {
  if (!readIntake(intake) || hasQuestionnaire(intake)) return [];
  const red = redFlagCount(intake);
  return [{
    key: 'intake',
    label: (
      <span>
        קליטה
        {red > 0 && (
          <span style={{ color: 'var(--c-danger)' }}> ({red === 1 ? 'דגל חוסם אחד' : `${red} דגלים חוסמים`})</span>
        )}
      </span>
    ),
    children: <IntakeTab intake={intake} caseId={null} />,
  }];
}
