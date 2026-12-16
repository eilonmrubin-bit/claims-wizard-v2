import type { ReactNode } from 'react';
import { guideAnchor } from './anchors';

/**
 * One topic inside a guide chapter: a heading with a stable id.
 * "?" help tips link to topics by this id (helpTexts.tsx, field `guide`).
 */
export function Topic({ id, title, children, sub = false }: {
  id: string; title: string; children: ReactNode;
  /** A sub-topic inside another topic: a smaller heading (normative background, user 16.12.2026) */
  sub?: boolean;
}) {
  return (
    <section id={guideAnchor(id)} className={sub ? 'guide-topic guide-subtopic' : 'guide-topic'}>
      {sub ? <h4>{title}</h4> : <h3>{title}</h3>}
      {children}
    </section>
  );
}
