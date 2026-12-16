import { BankOutlined, PlusOutlined, FolderOpenOutlined, ReadOutlined, FileTextOutlined } from '@ant-design/icons';
import { openBackground } from '../legal/background/topics';
import { useEffect } from 'react';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';

/** עורך התצהירים: דף ב-claude.ai שממיר כתב תביעה לתצהיר עדות ראשית או לתצהיר גילוי מסמכים. */
export const AFFIDAVIT_EDITOR_URL = 'https://claude.ai/artifact/K8xnTufGXMfj4f3cH2obSh';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
}

/**
 * Home screen: large pixel logo, ornamented two-tier gold title "אשף / התביעות",
 * a one-line description and the main actions.
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference }: HomeScreenProps) {
  // The home screen always opens at the top (scroll from the previous screen must not carry over)
  useEffect(() => { window.scrollTo(0, 0); }, []);
  return (
    <section className="home-screen" aria-label="מסך הבית">
      <div className="home-hero">
        <div className="home-logo"><AppLogo size={144} /></div>
        <h1 className="home-title">
          <span className="sr-only">אשף התביעות</span>
          <AppTitle idPrefix="cw-home" />
        </h1>
        <p className="home-tagline">מחשבון זכויות עובדים ומחולל כתבי תביעה</p>
      </div>

      <div className="home-actions">
        <button type="button" className="home-action home-action-primary" onClick={onNewCase}>
          <PlusOutlined />
          <span className="home-action-title">לקוח חדש</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenCases}>
          <FolderOpenOutlined />
          <span className="home-action-title">מנהל התיקים</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenReference}>
          <ReadOutlined />
          <span className="home-action-title">מדריך</span>
        </button>
        <button type="button" className="home-action" onClick={openBackground}>
          <BankOutlined />
          <span className="home-action-title">רקע נורמטיבי</span>
        </button>
        <a className="home-action" href={AFFIDAVIT_EDITOR_URL} target="_blank" rel="noopener noreferrer">
          <FileTextOutlined />
          <span className="home-action-title">עורך תצהירים</span>
        </a>
      </div>
    </section>
  );
}
