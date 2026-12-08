import type { ReactNode } from 'react';

/** Section keys of the "נתוני יסוד" part (from GET /reference). */
export type RefSectionKey = 'hours' | 'overtime' | 'rights' | 'limitation' | 'current';

export const refAnchor = (key: string) => `ref-${key}`;
export const guideAnchor = (id: string) => `guide-${id}`;

/** Scroll the guide drawer to an element by id. */
export function scrollToAnchor(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/** Link from guide text to a section of the "נתוני יסוד" part. */
export function RefLink({ to, children }: { to: RefSectionKey; children: ReactNode }) {
  return (
    <a
      href={`#${refAnchor(to)}`}
      className="guide-link"
      onClick={(e) => {
        e.preventDefault();
        scrollToAnchor(refAnchor(to));
      }}
    >
      {children}
    </a>
  );
}

/** Link from guide text to another guide chapter (by chapter id). */
export function GuideLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <a
      href={`#${guideAnchor(to)}`}
      className="guide-link"
      onClick={(e) => {
        e.preventDefault();
        scrollToAnchor(guideAnchor(to));
      }}
    >
      {children}
    </a>
  );
}
