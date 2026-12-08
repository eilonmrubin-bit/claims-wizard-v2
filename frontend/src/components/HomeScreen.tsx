import { PlusOutlined, FolderOpenOutlined, ReadOutlined } from '@ant-design/icons';
import AppLogo from './AppLogo';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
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
          <svg viewBox="0 20 720 222" aria-hidden="true" focusable="false">
            <defs>
              <linearGradient id="cw-home-gold" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#FFF4CC" />
                <stop offset="0.28" stopColor="#EBCB6E" />
                <stop offset="0.5" stopColor="#9C7424" />
                <stop offset="0.56" stopColor="#C9A44C" />
                <stop offset="0.78" stopColor="#F3DA8B" />
                <stop offset="1" stopColor="#6E4F14" />
              </linearGradient>
              <filter id="cw-home-bevel" x="-10%" y="-20%" width="120%" height="140%">
                <feGaussianBlur in="SourceAlpha" stdDeviation="1.6" result="b" />
                <feSpecularLighting in="b" surfaceScale="4" specularConstant="1.1" specularExponent="22" lightingColor="#FFF8E0" result="spec">
                  <feDistantLight azimuth="225" elevation="42" />
                </feSpecularLighting>
                <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn" />
                <feComposite in="SourceGraphic" in2="specIn" operator="arithmetic" k1="0" k2="1" k3="0.75" k4="0" result="lit" />
                <feDropShadow in="lit" dx="0" dy="4" stdDeviation="3" floodColor="#000" floodOpacity="0.75" />
              </filter>
            </defs>
            <g filter="url(#cw-home-bevel)" fill="url(#cw-home-gold)" stroke="#2A1D06">
              <rect x="120" y="84" width="170" height="7" strokeWidth="1.2" />
              <rect x="430" y="84" width="170" height="7" strokeWidth="1.2" />
              <path d="M120 88 l-14 -8 -14 8 14 8z M600 88 l14 -8 14 8 -14 8z" strokeWidth="1.5" />
              <text x="360" y="106" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                    fontSize="54" strokeWidth="2" paintOrder="stroke">{'א\u2009\u200aש\u2009\u200aף'}</text>
              <text x="360" y="205" textAnchor="middle" fontFamily="'Frank Ruhl Libre', serif" fontWeight={900}
                    fontSize="128" strokeWidth="3" paintOrder="stroke">התביעות</text>
              <rect x="150" y="226" width="420" height="6" strokeWidth="1.2" />
            </g>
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
