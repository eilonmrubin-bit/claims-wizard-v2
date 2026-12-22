/** The "קליטה" tab of the editor, present only when the case carries intake data */
import IntakeTab from './IntakeTab';
import { readIntake, redFlagCount } from './intake';

export function intakeTabItem(intake: unknown, caseId: string | null, savedAt?: unknown) {
  if (!readIntake(intake)) return [];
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
    children: <IntakeTab intake={intake} caseId={caseId} savedAt={savedAt} />,
  }];
}
