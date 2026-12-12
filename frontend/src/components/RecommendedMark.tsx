/**
 * Marks of a recommended field that was not answered yet (app/recommended.ts):
 * a gold "מומלץ" tag after the label, and the default the calculation uses under the control.
 */
import type { SSOTInput } from '../types';
import { pendingDefault } from '../app/recommended';

export function RecTag({ field, formData }: { field: string; formData: SSOTInput }) {
  return pendingDefault(field, formData) ? <span className="rec-tag">מומלץ</span> : null;
}

export function RecDefault({ field, formData }: { field: string; formData: SSOTInput }) {
  const text = pendingDefault(field, formData);
  return text ? <div className="rec-default">ברירת מחדל: {text}</div> : null;
}
