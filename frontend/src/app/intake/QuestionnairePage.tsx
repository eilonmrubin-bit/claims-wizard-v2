/** The page "שאלון קליטה" of a client opened from the questionnaire: its state, the differences from
 * the form, and the flags, each marked by the user once handled (user, 24.12.2026). */
import type { SSOTInput } from '../../types';
import IntakeTab from './IntakeTab';
import QuestionnaireStatus from './QuestionnaireStatus';
import { withFlagHandled } from './intake';

export default function QuestionnairePage({ input, onGo, onChange }: {
  input: SSOTInput;
  /** Go to a form section (its key) */
  onGo: (section: string) => void;
  /** The changed client; left out when the client is open for viewing only */
  onChange?: (next: SSOTInput) => void;
}) {
  return (
    <IntakeTab
      intake={input.intake}
      status={<QuestionnaireStatus input={input} onGo={onGo} onAnswered={onChange} />}
      onHandled={onChange && ((flag, handled) => onChange({ ...input, intake: withFlagHandled(input.intake, flag, handled) as SSOTInput['intake'] }))}
    />
  );
}
