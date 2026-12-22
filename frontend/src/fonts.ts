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
}

const SHEKEL = "'Shekel Sign'";

export const FONT_OPTIONS: FontOption[] = [
  { value: 'frank', label: 'פרנק רוהל', stack: `${SHEKEL}, 'Frank Ruhl Libre', 'David', 'Times New Roman', serif` },
  { value: 'david', label: 'דוד', stack: `${SHEKEL}, 'David', 'David CLM', 'Frank Ruhl Libre', serif` },
  { value: 'arial', label: 'אריאל', stack: `${SHEKEL}, 'Arial', 'Liberation Sans', 'Heebo', sans-serif` },
  // Installed with Windows (its licence does not allow bundling it)
  { value: 'segoe', label: 'Segoe UI', stack: `${SHEKEL}, 'Segoe UI', 'Arial', 'Liberation Sans', 'Heebo', sans-serif` },
  { value: 'heebo', label: 'היבו', stack: `${SHEKEL}, 'Heebo', 'Arial', sans-serif` },
  { value: 'assistant', label: 'אסיסטנט', stack: `${SHEKEL}, 'Assistant', 'Arial', sans-serif` },
  { value: 'rubik', label: 'רוביק', stack: `${SHEKEL}, 'Rubik', 'Arial', sans-serif` },
  { value: 'alef', label: 'אלף', stack: `${SHEKEL}, 'Alef', 'Arial', sans-serif` },
  { value: 'noto_serif', label: 'נוטו סריף', stack: `${SHEKEL}, 'Noto Serif Hebrew', 'David', serif` },
];

export const DEFAULT_FONT: UiFont = 'frank';

export const fontStack = (font: UiFont) =>
  (FONT_OPTIONS.find((f) => f.value === font) ?? FONT_OPTIONS[0]).stack;
