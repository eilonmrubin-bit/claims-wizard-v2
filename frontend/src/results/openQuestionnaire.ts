/**
 * Before a document is produced: a client opened from the questionnaire still has something to see to
 * (user, 24.12.2026). A warning only; the user may go on.
 */
import { Modal } from 'antd';
import type { SSOTInput } from '../types';
import { openRedFlags, openYellowFlags } from '../app/intake/intake';

/** How many flags of the questionnaire are still open; 0 for a client without one */
export const openQuestionnaireFlags = (input?: SSOTInput | null): number =>
  input ? openRedFlags(input) + openYellowFlags(input.intake) : 0;

export const openFlagsText = (n: number): string =>
  `${n === 1 ? 'נשארה אזהרה אחת מהשאלון שלא סומנה' : `נשארו ${n} אזהרות מהשאלון שלא סומנו`} כ"טופל". ייתכן שחסרים פרטים במסמך. האזהרות מופיעות בדף "שאלון קליטה" של הלקוח.`;

/** true = go on with the document */
export async function confirmOpenQuestionnaire(input?: SSOTInput | null): Promise<boolean> {
  const open = openQuestionnaireFlags(input);
  if (!open) return true;
  return new Promise<boolean>((resolve) => Modal.confirm({
    title: 'השאלון עוד לא טופל במלואו',
    content: openFlagsText(open),
    okText: 'הפק בכל זאת',
    cancelText: 'ביטול',
    onOk: () => resolve(true),
    onCancel: () => resolve(false),
  }));
}
