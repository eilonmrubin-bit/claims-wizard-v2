/**
 * The case-law summaries of docs/legal/LEGAL_TEXT.md ("פסיקה" of every topic) as guide text:
 * paragraphs and lists, "[מקור: ...]" as a quiet citation, "[לא אומת ...]" as an unverified mark,
 * and "**...**" as bold.
 */
import { createElement } from 'react';
import type { ReactNode } from 'react';
import { LEGAL_TEXT } from '../legalText';
import type { CaseLawText } from '../legalText';
import type { BackgroundSection } from './types';
import { Src, Unverified } from './Cite';

const MARK = /\[מקור: ([^\]]+)\]|\[(לא אומת[^\]]*)\]|\*\*(.+?)\*\*/g;

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  let at = 0;
  for (const m of text.matchAll(MARK)) {
    if (m.index > at) out.push(text.slice(at, m.index));
    if (m[1]) out.push(<Src>{m[1]}</Src>);
    else if (m[2]) out.push(<Unverified note={m[2]} />);
    else out.push(<b>{m[3]}</b>);
    at = m.index + m[0].length;
  }
  if (at < text.length) out.push(text.slice(at));
  return out;
}

const body = (s: CaseLawText): ReactNode => (
  <>
    {s.blocks.map((b, i) =>
      b.list
        ? <ul key={i}>{b.items.map((t, j) => createElement('li', { key: j }, ...inline(t)))}</ul>
        : createElement('p', { key: i }, ...inline(b.items[0])))}
  </>
);

export const caseLawOf = (topic: string): BackgroundSection[] =>
  (LEGAL_TEXT.caseLaw[topic] ?? []).map((s) => ({ id: s.id, title: s.title, gist: s.gist, body: body(s) }));
