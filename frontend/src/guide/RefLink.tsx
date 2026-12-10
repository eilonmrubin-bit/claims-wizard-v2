import type { ReactNode } from 'react';

import { guideAnchor, refAnchor } from './anchors';
import type { RefSectionKey } from './anchors';
import { useGuideNav } from './navigation';

/** A link inside the guide to any element id (chapter, topic, term, base-data section). */
export function AnchorLink({ id, children }: { id: string; children: ReactNode }) {
  const go = useGuideNav();
  return (
    <a
      href={`#${id}`}
      className="guide-link"
      onClick={(e) => {
        e.preventDefault();
        go(id);
      }}
    >
      {children}
    </a>
  );
}

/** Link from guide text to a section of the "נתוני יסוד" part. */
export function RefLink({ to, children }: { to: RefSectionKey; children: ReactNode }) {
  return <AnchorLink id={refAnchor(to)}>{children}</AnchorLink>;
}

/** Link from guide text to another guide chapter or topic (by its id). */
export function GuideLink({ to, children }: { to: string; children: ReactNode }) {
  return <AnchorLink id={guideAnchor(to)}>{children}</AnchorLink>;
}
