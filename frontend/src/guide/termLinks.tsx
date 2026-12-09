/** Base-data text with glossary terms linked to their entry in the guide. */
import type { ReactNode } from 'react';
import { TERMS } from './termsData';
import { TermLink } from './terms';

const ALIASES = TERMS.flatMap((t) => t.aliases.map((a) => ({ alias: a, id: t.id }))).sort(
  (a, b) => b.alias.length - a.alias.length,
);
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const ALIAS_RE = new RegExp(`(${ALIASES.map((a) => escape(a.alias)).join('|')})`, 'g');

/** Plain text with the first mention of each glossary term turned into a link to it. */
export function withTermLinks(text: string): ReactNode {
  const seen = new Set<string>();
  return text.split(ALIAS_RE).map((part, i) => {
    const hit = ALIASES.find((a) => a.alias === part);
    if (!hit || seen.has(hit.id)) return part;
    seen.add(hit.id);
    return <TermLink key={i} id={hit.id}>{part}</TermLink>;
  });
}
