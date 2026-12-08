import type { ReactNode } from 'react';

import { guideAnchor, refAnchor, scrollToAnchor } from './anchors';
import type { RefSectionKey } from './anchors';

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
