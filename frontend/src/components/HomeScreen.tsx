import { PlusOutlined, FolderOpenOutlined, ReadOutlined } from '@ant-design/icons';
import AppLogo from './AppLogo';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
}

/** One side of the ornamental rule: double line, scroll curl and a diamond at the outer end. */
function Flourish({ flip }: { flip?: boolean }) {
  return (
    <g transform={flip ? 'translate(600 0) scale(-1 1)' : undefined}>
      <path d="M92 207h150" strokeWidth="1.1" fill="none" stroke="#C9A44C" />
      <path d="M104 213h138" strokeWidth="0.7" fill="none" stroke="#C9A44C" />
      <path
        d="M92 207c-14 0-22 -9 -16 -17c5 -6 15 -3 13 4c-1.5 4.5 -7 4.5 -8 1"
        fill="none" stroke="#C9A44C" strokeWidth="1.6" strokeLinecap="round"
      />
      <path d="M104 213c-18 2 -32 -2 -40 -10" fill="none" stroke="#C9A44C" strokeWidth="0.9" strokeLinecap="round" />
      <path d="M60 210l-6 -4 -6 4 6 4z" fill="url(#cw-home-gold)" stroke="#2A1D06" strokeWidth="0.6" />
    </g>
  );
}

/** Four-point star used as sparkle. */
function Spark({ x, y, s }: { x: number; y: number; s: number }) {
  return (
    <path
      transform={`translate(${x} ${y}) scale(${s})`}
      d="M0-10C1-3 3-1 10 0 3 1 1 3 0 10-1 3-3 1-10 0-3-1-1-3 0-10z"
      fill="#F3DA8B"
    />
  );
}

/**
 * Home screen: large pixel logo, ornamented two-tier gold title "אשף / התביעות",
 * a one-line description and the three main actions.
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference }: HomeScreenProps) {
  return (
    <section className="home-screen" aria-label="מסך הבית">
      <div className="home-hero">
        <div className="home-logo"><AppLogo size={144} /></div>
        <h1 className="home-title">
          <span className="sr-only">אשף התביעות</span>
          <svg viewBox="0 0 600 236" aria-hidden="true" focusable="false">
            <defs>
              <linearGradient id="cw-home-gold" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#FFF4CC" />
                <stop offset="0.28" stopColor="#EBCB6E" />
                <stop offset="0.5" stopColor="#9C7424" />
                <stop offset="0.56" stopColor="#C9A44C" />
                <stop offset="0.78" stopColor="#F3DA8B" />
                <stop offset="1" stopColor="#6E4F14" />
              </linearGradient>
              <filter id="cw-home-bevel" x="-8%" y="-20%" width="116%" height="140%">
                <feGaussianBlur in="SourceAlpha" stdDeviation="1.3" result="b" />
                <feSpecularLighting in="b" surfaceScale="3.2" specularConstant="1.1" specularExponent="22" lightingColor="#FFF8E0" result="spec">
                  <feDistantLight azimuth="225" elevation="42" />
                </feSpecularLighting>
                <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn" />
                <feComposite in="SourceGraphic" in2="specIn" operator="arithmetic" k1="0" k2="1" k3="0.75" k4="0" result="lit" />
                <feDropShadow in="lit" dx="0" dy="3" stdDeviation="2.2" floodColor="#000" floodOpacity="0.5" />
              </filter>
            </defs>
            <g filter="url(#cw-home-bevel)">
              {/* top tier: "אשף" between double rules ending in diamonds */}
              <g fill="url(#cw-home-gold)" stroke="#2A1D06">
                <rect x="138" y="44" width="92" height="4" strokeWidth="0.8" />
                <rect x="370" y="44" width="92" height="4" strokeWidth="0.8" />
                <rect x="150" y="52" width="80" height="1.8" strokeWidth="0.4" />
                <rect x="370" y="52" width="80" height="1.8" strokeWidth="0.4" />
                <path d="M138 46l-10 -6 -10 6 10 6z M462 46l10 -6 10 6 -10 6z" strokeWidth="1" />
                <text x="300" y="62" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                      fontSize="46" strokeWidth="1.8" paintOrder="stroke">{'א  ש  ף'}</text>
                {/* bottom tier */}
                <text x="300" y="186" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                      fontSize="128" strokeWidth="3" paintOrder="stroke">התביעות</text>
              </g>
              {/* ornamental rule under the title */}
              <Flourish />
              <Flourish flip />
              <path d="M300 200l9 10 -9 10 -9 -10z" fill="url(#cw-home-gold)" stroke="#2A1D06" strokeWidth="0.8" />
              <path d="M262 210h22M316 210h22" stroke="#C9A44C" strokeWidth="1.2" />
            </g>
            <Spark x={112} y={40} s={0.7} />
            <Spark x={494} y={30} s={0.5} />
            <Spark x={520} y={96} s={0.35} />
            <Spark x={78} y={112} s={0.4} />
          </svg>
        </h1>
        <p className="home-tagline">חישוב זכויות עובדים לפי דיני העבודה בישראל, והכנת נתונים לכתב תביעה</p>
      </div>

      <div className="home-actions">
        <button type="button" className="home-action home-action-primary" onClick={onNewCase}>
          <PlusOutlined />
          <span className="home-action-title">תיק חדש</span>
          <span className="home-action-sub">פתיחת תיק ריק והזנת פרטי העובד</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenCases}>
          <FolderOpenOutlined />
          <span className="home-action-title">התיקים שלי</span>
          <span className="home-action-sub">פתיחה, חיפוש ומחיקה של תיקים שמורים</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenReference}>
          <ReadOutlined />
          <span className="home-action-title">ערכים קבועים</span>
          <span className="home-action-sub">שכר מינימום, תעריפים וקבועים שהתוכנה משתמשת בהם</span>
        </button>
      </div>
    </section>
  );
}
