import { useRef } from 'react';
import type { KeyboardEvent } from 'react';
import { DEFAULT_FONT, FONT_OPTIONS } from '../fonts';
import type { UiFont } from '../fonts';

/** Font choice for the program's screens: one card per font, each drawn in its own font. */
export default function FontPicker({ value, onChange }: { value: UiFont; onChange: (f: UiFont) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  // Arrow keys move between the cards like a radio group (RTL: right arrow = previous)
  const onKey = (e: KeyboardEvent, i: number) => {
    const step = { ArrowLeft: 1, ArrowDown: 1, ArrowRight: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const next = (i + step + FONT_OPTIONS.length) % FONT_OPTIONS.length;
    refs.current[next]?.focus();
    onChange(FONT_OPTIONS[next].value);
  };

  return (
    <div className="font-picker" role="radiogroup" aria-label="גופן">
      {FONT_OPTIONS.map((f, i) => {
        const checked = f.value === value;
        return (
          <button
            key={f.value}
            ref={(el) => { refs.current[i] = el; }}
            type="button"
            role="radio"
            aria-checked={checked}
            tabIndex={checked ? 0 : -1}
            className={`font-card${checked ? ' is-active' : ''}`}
            style={{ fontFamily: f.stack }}
            onClick={() => onChange(f.value)}
            onKeyDown={(e) => onKey(e, i)}
          >
            <span className="font-card-name">{f.label}</span>
            <span className="font-card-sample">כתב תביעה 1,234 ₪</span>
            {f.value === DEFAULT_FONT && <span className="font-card-default">ברירת מחדל</span>}
          </button>
        );
      })}
    </div>
  );
}
