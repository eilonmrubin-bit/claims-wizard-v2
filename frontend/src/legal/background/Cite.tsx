/** A ruling or source cited inside the background text, in parentheses and a quieter colour. */
export function Src({ children }: { children: string }) {
  return <span className="bg-cite">({children})</span>;
}

/**
 * Marks a statement whose source was not checked in the ruling or statute itself (user's rule,
 * 21.12.2026: only verified sources; anything else is marked). Shown in the text, so it is read.
 */
export function Unverified({ note = 'לא אומת בנבו' }: { note?: string }) {
  return <span className="bg-unverified">[{note}]</span>;
}
