import { AppstoreOutlined, PlusOutlined, FolderOpenOutlined, ReadOutlined, SearchOutlined, FileTextOutlined } from '@ant-design/icons';
import { message } from 'antd';
import { useEffect, useState } from 'react';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import LibrarySearchDialog from '../hub/LibrarySearchDialog';
import QuestionnaireImport from './QuestionnaireImport';
import { TOOLS_CHANGED, hub } from '../hub/api';
import type { HubTool } from '../hub/api';

/** עורך התצהירים: דף ב-claude.ai שממיר כתב תביעה לתצהיר עדות ראשית או לתצהיר גילוי מסמכים. */
export const AFFIDAVIT_EDITOR_URL = 'https://claude.ai/artifact/K8xnTufGXMfj4f3cH2obSh';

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
        <button type="button" className="home-action home-action-primary" onClick={onNewCase}>
          <PlusOutlined />
          <span className="home-action-title">לקוח חדש</span>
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
        <a className="home-action" href={AFFIDAVIT_EDITOR_URL} target="_blank" rel="noopener noreferrer">
          <FileTextOutlined />
          <span className="home-action-title">עורך תצהירים</span>
        </a>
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

      <LibrarySearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} onOpenClient={onOpenClient} />
    </section>
  );
}
