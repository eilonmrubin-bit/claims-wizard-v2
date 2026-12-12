import { usePreferences } from '../preferences';
import { TITLE_LAYOUTS } from './titleLayouts';

/**
 * The two-tier gold title "אשף / התביעות" (home screen, saved cases), drawn in the font chosen in Settings
 * with that font's own layout (titleLayouts.ts). Decorative: pair it with text for readers.
 */
export default function AppTitle({ idPrefix }: { idPrefix: string }) {
  const { prefs } = usePreferences();
  const L = TITLE_LAYOUTS[prefs.ui_font] ?? TITLE_LAYOUTS.frank;
  const c = 360;
  const tl = c - L.topRuleOuter, tr = c + L.topRuleInner, tw = L.topRuleOuter - L.topRuleInner;
  const my = L.topRuleY + 4; // middle of the top rules (they are 7 high), where the end diamonds sit
  return (
    <svg viewBox="0 20 720 222" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${idPrefix}-gold`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#FFF4CC" />
          <stop offset="0.28" stopColor="#EBCB6E" />
          <stop offset="0.5" stopColor="#9C7424" />
          <stop offset="0.56" stopColor="#C9A44C" />
          <stop offset="0.78" stopColor="#F3DA8B" />
          <stop offset="1" stopColor="#6E4F14" />
        </linearGradient>
        <filter id={`${idPrefix}-bevel`} x="-10%" y="-20%" width="120%" height="140%">
          <feGaussianBlur in="SourceAlpha" stdDeviation="1.6" result="b" />
          <feSpecularLighting in="b" surfaceScale="4" specularConstant="1.1" specularExponent="22" lightingColor="#FFF8E0" result="spec">
            <feDistantLight azimuth="225" elevation="42" />
          </feSpecularLighting>
          <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn" />
          <feComposite in="SourceGraphic" in2="specIn" operator="arithmetic" k1="0" k2="1" k3="0.75" k4="0" result="lit" />
          <feDropShadow in="lit" dx="0" dy="4" stdDeviation="3" floodColor="#000" floodOpacity="0.75" />
        </filter>
      </defs>
      <g filter={`url(#${idPrefix}-bevel)`} fill={`url(#${idPrefix}-gold)`} stroke="#2A1D06">
        <rect x={tl} y={L.topRuleY} width={tw} height="7" strokeWidth="1.2" />
        <rect x={tr} y={L.topRuleY} width={tw} height="7" strokeWidth="1.2" />
        <path d={`M${tl} ${my} l-14 -8 -14 8 14 8z M${c + L.topRuleOuter} ${my} l14 -8 14 8 -14 8z`} strokeWidth="1.5" />
        <text x={c} y={L.topY} textAnchor="middle" fontFamily={L.family} fontWeight={L.weight}
              fontSize={L.topSize} strokeWidth={L.topStroke} paintOrder="stroke">{'א\u2009\u200aש\u2009\u200aף'}</text>
        <text x={c} y={L.bottomY} textAnchor="middle" fontFamily={L.family} fontWeight={L.weight}
              fontSize={L.bottomSize} strokeWidth={L.bottomStroke} paintOrder="stroke">התביעות</text>
        <rect x={c - L.bottomRuleHalf} y={L.bottomRuleY} width={2 * L.bottomRuleHalf} height="6" strokeWidth="1.2" />
      </g>
    </svg>
  );
}
