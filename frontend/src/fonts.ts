/**
 * Fonts for the program's screens (Settings › מראה › גופן).
 * The exported statement of claim keeps its own font (David); this changes only the app.
 * 'Shekel Sign' stays first in every stack: ₪ is always drawn in Heebo (user, 9.12).
 */
import './fonts.css';

export type UiFont = 'frank' | 'david' | 'arial' | 'segoe' | 'heebo' | 'assistant' | 'rubik' | 'alef' | 'noto_serif';

export interface FontOption {
  value: UiFont;
  /** Name shown in Settings, drawn in the font itself */
  label: string;
  /** CSS font-family stack */
  stack: string;
  /** Width of "20:00-06:30" in bold, in em: the week editor sizes the hours to one line by it (index.css) */
  timeEm: number;
}

const SHEKEL = "'Shekel Sign'";

export const FONT_OPTIONS: FontOption[] = [
  { value: 'frank', label: 'פרנק רוהל', stack: `${SHEKEL}, 'Frank Ruhl Libre', 'David', 'Times New Roman', serif`, timeEm: 5.55 },
  { value: 'david', label: 'דוד', stack: `${SHEKEL}, 'David', 'David CLM', 'Frank Ruhl Libre', serif`, timeEm: 5.55 },
  { value: 'arial', label: 'אריאל', stack: `${SHEKEL}, 'Arial', 'Liberation Sans', 'Heebo', sans-serif`, timeEm: 5.45 },
  // Installed with Windows (its licence does not allow bundling it)
  { value: 'segoe', label: 'Segoe UI', stack: `${SHEKEL}, 'Segoe UI', 'Arial', 'Liberation Sans', 'Heebo', sans-serif`, timeEm: 5.8 },
  { value: 'heebo', label: 'היבו', stack: `${SHEKEL}, 'Heebo', 'Arial', sans-serif`, timeEm: 5.55 },
  { value: 'assistant', label: 'אסיסטנט', stack: `${SHEKEL}, 'Assistant', 'Arial', sans-serif`, timeEm: 5.1 },
  { value: 'rubik', label: 'רוביק', stack: `${SHEKEL}, 'Rubik', 'Arial', sans-serif`, timeEm: 6.45 },
  { value: 'alef', label: 'אלף', stack: `${SHEKEL}, 'Alef', 'Arial', sans-serif`, timeEm: 5.95 },
  { value: 'noto_serif', label: 'נוטו סריף', stack: `${SHEKEL}, 'Noto Serif Hebrew', 'David', serif`, timeEm: 5.45 },
];

export const DEFAULT_FONT: UiFont = 'frank';

/** How early the week editor has to shorten a shift's text (index.css, data-font-width) */
const WIDE_FONTS: UiFont[] = ['arial', 'segoe', 'rubik', 'alef'];
const COMPACT_FONTS: UiFont[] = ['frank', 'david', 'assistant'];

/** Hands the chosen font's stack and widths to index.css */
export function applyFont(font: UiFont, root: HTMLElement = document.documentElement) {
  const option = FONT_OPTIONS.find((f) => f.value === font) ?? FONT_OPTIONS[0];
  root.style.setProperty('--ui-font', option.stack);
  root.style.setProperty('--doc-font', option.stack);
  root.style.setProperty('--time-em', String(option.timeEm));
  root.dataset.fontWidth = WIDE_FONTS.includes(option.value) ? 'wide'
    : COMPACT_FONTS.includes(option.value) ? 'compact' : 'regular';
}
