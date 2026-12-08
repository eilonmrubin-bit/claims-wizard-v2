/** Section keys of the "נתוני יסוד" part (from GET /reference). */
export type RefSectionKey = 'hours' | 'overtime' | 'rights' | 'limitation' | 'current';

export const refAnchor = (key: string) => `ref-${key}`;
export const guideAnchor = (id: string) => `guide-${id}`;

/** Scroll the guide drawer to an element by id. */
export function scrollToAnchor(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
