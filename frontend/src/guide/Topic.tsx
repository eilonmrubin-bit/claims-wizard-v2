import type { ReactNode } from 'react';
import { guideAnchor } from './anchors';

/**
 * One topic inside a guide chapter: a heading with a stable id.
 * "?" help tips link to topics by this id (helpTexts.tsx, field `guide`).
 */
export function Topic({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={guideAnchor(id)} className="guide-topic">
      <h3>{title}</h3>
      {children}
    </section>
  );
}
