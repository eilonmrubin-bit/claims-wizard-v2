/** A ruling or source cited inside the background text, in parentheses and a quieter colour. */
export function Src({ children }: { children: string }) {
  return <span className="bg-cite">({children})</span>;
}
