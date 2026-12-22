/**
 * Undo / redo as curved arrows in opposite directions, like Word. In a right-to-left interface
 * "back" is to the right, so undo points right and redo points left (Fluent's icons flip too).
 */
const PATH = 'M7 4.5 3.5 8 7 11.5M3.8 8h7.7a4.25 4.25 0 0 1 0 8.5H8';

function CurvedArrow({ flip }: { flip?: boolean }) {
  return (
    <span className="anticon" aria-hidden="true">
      <svg viewBox="0 0 20 20" width="1em" height="1em" focusable="false">
        <path d={PATH} transform={flip ? 'translate(20 0) scale(-1 1)' : undefined}
          fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}

export const UndoGlyph = () => <CurvedArrow flip />;
export const RedoGlyph = () => <CurvedArrow />;
