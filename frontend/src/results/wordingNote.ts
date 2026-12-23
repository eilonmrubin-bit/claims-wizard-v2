import { Modal } from 'antd';
import { showError } from '../app/notify';

/** What the server says of the manager's wording (X-Wording) → what the user should know, or null. */
export function wordingMessage(note: string | null | undefined, doc: string): string | null {
  if (note === 'not-applied') {
    return `${doc} הופק בנוסח הרגיל של התוכנה, כי הנוסחים שנטענו לא התאימו לתיק הזה. הסכומים תקינים.`;
  }
  if (note === 'outdated') {
    return `${doc} הופק, אבל חלק מהתיקונים מעורך הנוסחים כבר לא חלים. הרשימה בהגדרות › כתב תביעה › תיקונים שלא חלים.`;
  }
  const left = Number(note?.match(/^affidavit-(\d+)$/)?.[1] ?? 0);
  if (!left) return null;
  const what = left === 1 ? 'פסקה אחת מסומנת' : `${left} פסקאות מסומנות`;
  return `${doc} הופק. ${what} בצהוב, כי הנוסח שלהן תוקן בכתב התביעה ויש להתאים אותו לגוף ראשון.`;
}

export function wordingNote(answer: Response | null | undefined, doc: string): void {
  const note = answer?.headers.get('X-Wording');
  const text = wordingMessage(note, doc);
  if (!text) return;
  if (note === 'not-applied') showError(text);
  else Modal.info({ title: 'נוסחי המנהל', content: text, okText: 'הבנתי' });
}
