import type { SSOTInput } from '../types';

/** Free notes of the form sections (user, 24.12.2026), by section key. The first section keeps the
 *  client's own notes (case_metadata.notes). Notes never reach the calculation. */
export const sectionNote = (input: SSOTInput, key: string): string =>
  input.case_metadata.section_notes?.[key] ?? '';

/** The notes with one section's text replaced; an emptied note is removed */
export function withSectionNote(notes: Record<string, string> | undefined, key: string, text: string): Record<string, string> {
  const next = { ...notes };
  if (text.trim()) next[key] = text;
  else delete next[key];
  return next;
}
