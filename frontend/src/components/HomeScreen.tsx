import { PlusOutlined, FolderOpenOutlined, ReadOutlined } from '@ant-design/icons';
import { Badge } from 'antd';
import { useEffect, useState } from 'react';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import NewClaimDialog from './NewClaimDialog';
import { useReadyQuestionnaires } from './useReadyQuestionnaires';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
  onOpenClient: (caseId: string) => void;
}

/**
 * Home screen: large pixel logo, ornamented two-tier gold title "אשף / התביעות",
 * a one-line description and the main actions (user, 21.12.2026: לקוח חדש, מנהל התיקים, מדריך; the affidavit is exported from inside each client).
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference, onOpenClient }: HomeScreenProps) {
  // "לקוח חדש" opens "עריכת תביעה חדשה": the client is opened from a questionnaire (or empty)
  const [newClaim, setNewClaim] = useState(false);
  const { ready, updates, load: reloadReady } = useReadyQuestionnaires();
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
        <button type="button" className="home-action home-action-primary" onClick={() => setNewClaim(true)}>
          <Badge count={ready.length + updates.length} size="small" offset={[8, 0]}><PlusOutlined /></Badge>
          <span className="home-action-title">לקוח חדש</span>
          {ready.length > 0 && (
            <span className="home-action-sub">{ready.length === 1 ? 'שאלון אחד מוכן להכנה' : `${ready.length} שאלונים מוכנים להכנה`}</span>
          )}
          {updates.length > 0 && (
            <span className="home-action-sub">{updates.length === 1 ? 'עדכון אחד מנסרין' : `${updates.length} עדכונים מנסרין`}</span>
          )}
        </button>
        <button type="button" className="home-action" onClick={onOpenCases}>
          <FolderOpenOutlined />
          <span className="home-action-title">מנהל התיקים</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenReference}>
          <ReadOutlined />
          <span className="home-action-title">מדריך</span>
        </button>
      </div>

      <NewClaimDialog
        open={newClaim}
        onClose={() => { setNewClaim(false); reloadReady(); }}
        onOpenClient={onOpenClient}
        onNewEmpty={onNewCase}
      />
    </section>
  );
}
