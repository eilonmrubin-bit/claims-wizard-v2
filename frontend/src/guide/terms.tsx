/** Glossary chapter of the guide, and links to its entries. Entries: termsData.tsx. */
import { Fragment } from 'react';
import type { ReactNode } from 'react';
import { scrollToAnchor } from './anchors';
import { RefLink } from './RefLink';
import { TERMS, termAnchor } from './termsData';

/** The glossary chapter body. */
export function TermsChapter() {
  return (
    <>
      <dl className="terms">
        {TERMS.map((t) => (
          <Fragment key={t.id}>
            <dt id={termAnchor(t.id)}>{t.title}</dt>
            <dd>{t.body}</dd>
          </Fragment>
        ))}
      </dl>
      <p>הערכים עצמם (ספים, שעות ושיעורים): <RefLink to="overtime">שעות נוספות ומנוחה</RefLink>.</p>
    </>
  );
}

/** Link to a glossary entry. */
export function TermLink({ id, children }: { id: string; children: ReactNode }) {
  return (
    <a
      href={`#${termAnchor(id)}`}
      className="guide-link"
      onClick={(e) => {
        e.preventDefault();
        scrollToAnchor(termAnchor(id));
      }}
    >
      {children}
    </a>
  );
}

