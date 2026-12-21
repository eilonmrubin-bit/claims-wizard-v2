import { AppstoreOutlined, BankOutlined, PlusOutlined, FolderOpenOutlined, ReadOutlined, SearchOutlined } from '@ant-design/icons';
import { Badge, message } from 'antd';
import { openBackground } from '../legal/background/topics';
import { useEffect, useState } from 'react';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import LibrarySearchDialog from '../hub/LibrarySearchDialog';
import QuestionnaireImport from './QuestionnaireImport';
import NewClaimDialog from './NewClaimDialog';
import { useReadyQuestionnaires } from './useReadyQuestionnaires';
import { TOOLS_CHANGED, hub } from '../hub/api';
import type { HubTool } from '../hub/api';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
  onOpenClient: (caseId: string) => void;
}

/**
 * Home screen: large pixel logo, ornamented two-tier gold title "אשף / התביעות",
 * a one-line description, the main actions, and the office's other tools (Settings › כלים).
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference, onOpenClient }: HomeScreenProps) {
  const [searchOpen, setSearchOpen] = useState(false);
  // "לקוח חדש" opens "עריכת תביעה חדשה": the client is opened from a questionnaire (or empty)
  const [newClaim, setNewClaim] = useState(false);
  const { ready, load: reloadReady } = useReadyQuestionnaires();
  const [tools, setTools] = useState<HubTool[]>([]);
  // The home screen always opens at the top (scroll from the previous screen must not carry over)
  useEffect(() => { window.scrollTo(0, 0); }, []);
  useEffect(() => {
    const load = () => hub.tools().then(setTools).catch(() => setTools([]));
    load();
    window.addEventListener(TOOLS_CHANGED, load);
    return () => window.removeEventListener(TOOLS_CHANGED, load);
  }, []);

  const openTool = async (id: string) => {
    try { await hub.openTool(id); } catch (e) { message.error((e as Error).message); }
  };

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
          <Badge count={ready.length} size="small" offset={[8, 0]}><PlusOutlined /></Badge>
          <span className="home-action-title">לקוח חדש</span>
          {ready.length > 0 && (
            <span className="home-action-sub">{ready.length === 1 ? 'שאלון אחד מוכן להכנה' : `${ready.length} שאלונים מוכנים להכנה`}</span>
          )}
        </button>
        <button type="button" className="home-action" onClick={onOpenCases}>
          <FolderOpenOutlined />
          <span className="home-action-title">מנהל התיקים</span>
        </button>
        <QuestionnaireImport variant="home" onOpen={onOpenClient} />
        <button type="button" className="home-action" onClick={() => setSearchOpen(true)}>
          <SearchOutlined />
          <span className="home-action-title">חיפוש במאגר</span>
        </button>
        <button type="button" className="home-action" onClick={onOpenReference}>
          <ReadOutlined />
          <span className="home-action-title">מדריך</span>
        </button>
        <button type="button" className="home-action" onClick={openBackground}>
          <BankOutlined />
          <span className="home-action-title">רקע נורמטיבי</span>
        </button>
      </div>

      {tools.length > 0 && (
        <div className="home-actions home-tools" aria-label="כלים">
          {tools.map((t) => (
            <button key={t.id} type="button" className="home-action" onClick={() => openTool(t.id)}>
              <AppstoreOutlined />
              <span className="home-action-title">{t.name}</span>
            </button>
          ))}
        </div>
      )}

      <NewClaimDialog
        open={newClaim}
        onClose={() => { setNewClaim(false); reloadReady(); }}
        onOpenClient={onOpenClient}
        onNewEmpty={onNewCase}
      />
      <LibrarySearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} onOpenClient={onOpenClient} />
    </section>
  );
}
