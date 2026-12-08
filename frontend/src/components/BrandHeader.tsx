import AppLogo from './AppLogo';

/**
 * Home-screen brand header: the large pixel logo beside the two-tier gold title "אשף / התביעות".
 * The title is drawn as SVG (gold gradient + light bevel) so it stays sharp at any zoom.
 */
export default function BrandHeader() {
  return (
    <div className="brand-header" role="banner" aria-label="אשף התביעות">
      <AppLogo size={96} />
      <svg className="brand-title" viewBox="0 0 300 112" aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id="cw-brand-gold" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#FFF4CC" />
            <stop offset="0.28" stopColor="#EBCB6E" />
            <stop offset="0.5" stopColor="#9C7424" />
            <stop offset="0.56" stopColor="#C9A44C" />
            <stop offset="0.78" stopColor="#F3DA8B" />
            <stop offset="1" stopColor="#6E4F14" />
          </linearGradient>
          <filter id="cw-brand-bevel" x="-10%" y="-20%" width="120%" height="140%">
            <feGaussianBlur in="SourceAlpha" stdDeviation="0.8" result="b" />
            <feSpecularLighting in="b" surfaceScale="2" specularConstant="1.1" specularExponent="22" lightingColor="#FFF8E0" result="spec">
              <feDistantLight azimuth="225" elevation="42" />
            </feSpecularLighting>
            <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn" />
            <feComposite in="SourceGraphic" in2="specIn" operator="arithmetic" k1="0" k2="1" k3="0.7" k4="0" result="lit" />
            <feDropShadow in="lit" dx="0" dy="2" stdDeviation="1.4" floodColor="#000" floodOpacity="0.45" />
          </filter>
        </defs>
        <g filter="url(#cw-brand-bevel)" fill="url(#cw-brand-gold)" stroke="#2A1D06">
          {/* top tier: rules with diamond ends around "אשף" */}
          <rect x="44" y="27" width="62" height="3.5" strokeWidth="0.7" />
          <rect x="194" y="27" width="62" height="3.5" strokeWidth="0.7" />
          <path d="M44 28.75l-7 -4 -7 4 7 4z M256 28.75l7 -4 7 4 -7 4z" strokeWidth="0.8" />
          <text x="150" y="40" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                fontSize="30" strokeWidth="1.2" paintOrder="stroke">{'א  ש  ף'}</text>
          {/* bottom tier */}
          <text x="150" y="96" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                fontSize="64" strokeWidth="1.6" paintOrder="stroke">התביעות</text>
          <rect x="62" y="104" width="176" height="3" strokeWidth="0.6" />
        </g>
      </svg>
    </div>
  );
}
