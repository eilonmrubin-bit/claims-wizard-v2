/**
 * The two-tier gold title "אשף / התביעות" drawn in each font offered in Settings › מראה › גופן.
 * Each font has its own sizes and rule positions: the letter heights and widths differ between fonts,
 * so one layout only fits Frank Ruhl Libre. Numbers are in the title's SVG units (viewBox 720 × 222);
 * they were measured from each font's real glyphs (ink width and letter height of the two words)
 * and balanced so every font fills the same box: the bottom word about as wide as its rule,
 * the top word about 42% of its height, the same gaps between the words and the rules.
 * Frank Ruhl Libre keeps the numbers of the originally approved title (8.12).
 */
import type { UiFont } from '../fonts';

export interface TitleLayout {
  /** CSS font-family for both words (the chosen font, then fallbacks) */
  family: string;
  /** Heaviest weight the font has (bundled or installed with Windows) */
  weight: number;
  /** "אשף": font size and baseline */
  topSize: number;
  topY: number;
  /** "התביעות": font size and baseline */
  bottomSize: number;
  bottomY: number;
  /** Rules beside "אשף": vertical position, inner end and outer end (distance from the centre) */
  topRuleY: number;
  topRuleInner: number;
  topRuleOuter: number;
  /** Rule under "התביעות": vertical position and half its width */
  bottomRuleY: number;
  bottomRuleHalf: number;
  /** Outline widths of the two words */
  topStroke: number;
  bottomStroke: number;
}

export const TITLE_LAYOUTS: Record<Exclude<UiFont, 'segoe'>, TitleLayout> = {
  frank: {
    family: "'Frank Ruhl Libre', serif", weight: 900,
    topSize: 54, topY: 106, bottomSize: 128, bottomY: 205,
    topRuleY: 84, topRuleInner: 70, topRuleOuter: 240, bottomRuleY: 226, bottomRuleHalf: 210,
    topStroke: 2, bottomStroke: 3,
  },
  david: {
    family: "'David', 'David CLM', 'Frank Ruhl Libre', serif", weight: 700,
    topSize: 55, topY: 110, bottomSize: 131, bottomY: 207,
    topRuleY: 89, topRuleInner: 74, topRuleOuter: 246, bottomRuleY: 222, bottomRuleHalf: 216,
    topStroke: 2, bottomStroke: 3,
  },
  arial: {
    family: "'Arial', 'Liberation Sans', 'Heebo', sans-serif", weight: 700,
    topSize: 55, topY: 113, bottomSize: 130, bottomY: 203,
    topRuleY: 94, topRuleInner: 78, topRuleOuter: 264, bottomRuleY: 219, bottomRuleHalf: 234,
    topStroke: 1.8, bottomStroke: 2.6,
  },
  heebo: {
    family: "'Heebo', 'Arial', sans-serif", weight: 800,
    topSize: 51, topY: 114, bottomSize: 120, bottomY: 206,
    topRuleY: 94, topRuleInner: 78, topRuleOuter: 258, bottomRuleY: 218, bottomRuleHalf: 228,
    topStroke: 1.8, bottomStroke: 2.6,
  },
  assistant: {
    family: "'Assistant', 'Arial', sans-serif", weight: 800,
    topSize: 52, topY: 113, bottomSize: 124, bottomY: 206,
    topRuleY: 93, topRuleInner: 76, topRuleOuter: 254, bottomRuleY: 219, bottomRuleHalf: 224,
    topStroke: 1.8, bottomStroke: 2.6,
  },
  rubik: {
    family: "'Rubik', 'Arial', sans-serif", weight: 800,
    topSize: 50, topY: 114, bottomSize: 118, bottomY: 205,
    topRuleY: 95, topRuleInner: 74, topRuleOuter: 264, bottomRuleY: 218, bottomRuleHalf: 234,
    topStroke: 1.8, bottomStroke: 2.6,
  },
  alef: {
    family: "'Alef', 'Arial', sans-serif", weight: 700,
    topSize: 54, topY: 113, bottomSize: 128, bottomY: 203,
    topRuleY: 94, topRuleInner: 75, topRuleOuter: 268, bottomRuleY: 219, bottomRuleHalf: 238,
    topStroke: 1.8, bottomStroke: 2.6,
  },
  noto_serif: {
    family: "'Noto Serif Hebrew', 'David', serif", weight: 900,
    topSize: 49, topY: 109, bottomSize: 117, bottomY: 207,
    topRuleY: 88, topRuleInner: 72, topRuleOuter: 242, bottomRuleY: 223, bottomRuleHalf: 212,
    topStroke: 2, bottomStroke: 3,
  },
};

/** Ink of the two words in the Arial layout, in the title's units: Segoe UI fills the same box */
const TARGET = { bottomWidth: 504, bottomHeight: 79, topHeight: 34 };
let segoe: TitleLayout | null = null;

/**
 * Segoe UI comes with Windows and its licence does not allow bundling it, so its letters are
 * measured on the user's computer: the same box as Arial's, whatever version is installed.
 */
function segoeLayout(): TitleLayout {
  const base: TitleLayout = { ...TITLE_LAYOUTS.arial, family: "'Segoe UI', 'Arial', 'Liberation Sans', 'Heebo', sans-serif" };
  const ctx = document.createElement('canvas').getContext('2d');
  if (!ctx) return base;
  ctx.font = `${base.weight} 100px ${base.family}`;
  const word = ctx.measureText('התביעות');
  const letter = ctx.measureText('ה').actualBoundingBoxAscent;
  const width = word.actualBoundingBoxLeft + word.actualBoundingBoxRight;
  if (!(width > 0 && letter > 0)) return base;
  const bottomSize = (TARGET.bottomWidth / width) * 100;
  // Lower letters than Arial's: the top word and its rules come down by the difference
  const down = TARGET.bottomHeight - (letter * bottomSize) / 100;
  return {
    ...base,
    bottomSize,
    topSize: (TARGET.topHeight / letter) * 100,
    topY: base.topY + down,
    topRuleY: base.topRuleY + down,
  };
}

export function titleLayout(font: UiFont): TitleLayout {
  if (font === 'segoe') return (segoe ??= segoeLayout());
  return TITLE_LAYOUTS[font] ?? TITLE_LAYOUTS.frank;
}
