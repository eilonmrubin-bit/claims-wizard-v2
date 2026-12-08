/** Section keys of the "נתוני יסוד" part (from GET /reference). */
export type RefSectionKey = 'hours' | 'overtime' | 'rights' | 'limitation' | 'current';

export const refAnchor = (key: string) => `ref-${key}`;
export const guideAnchor = (id: string) => `guide-${id}`;

/** Smooth scrolling unless animations are switched off in settings — then jump at once. */
export function scrollBehavior(): ScrollBehavior {
  return document.documentElement.classList.contains('motion-off') ? 'auto' : 'smooth';
}

/** Scroll the guide page to an element by id. */
export function scrollToAnchor(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
}
