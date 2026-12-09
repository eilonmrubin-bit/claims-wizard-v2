/**
 * Crisp status marks drawn as shapes (not font glyphs): a font "!" is a thin stroke that
 * blurs at 125%/150% display scale. Sized by font-size, coloured by currentColor.
 */
export function ExclamationGlyph() {
  // Square, bold, symmetric about x = 8 and centred on y = 8; edges snapped to device pixels
  return (
    <svg className="status-glyph" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false" shapeRendering="crispEdges">
      <rect x="6.5" y="1.75" width="3" height="8.5" fill="currentColor" />
      <rect x="6.5" y="11.25" width="3" height="3" fill="currentColor" />
    </svg>
  );
}

export function CheckGlyph() {
  return (
    <svg className="status-glyph" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false">
      <path d="M3.2 8.4l3.1 3.1 6.5-6.9" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** Keyboard (settings › קיצורי מקלדת); same outline weight as the Ant Design icons beside it */
export function KeyboardGlyph() {
  return (
    <span className="anticon" role="img" aria-hidden="true">
      <svg viewBox="0 0 16 16" width="1em" height="1em" focusable="false">
        <rect x="1" y="3.5" width="14" height="9" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.1" />
        <path d="M3.5 6.2h1M6 6.2h1M8.5 6.2h1M11 6.2h1.5M3.5 8.2h1.5M6.5 8.2h1M9 8.2h1M11.5 8.2h1M5 10.2h6" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
      </svg>
    </span>
  );
}
