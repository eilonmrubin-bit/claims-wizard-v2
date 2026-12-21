import {
  AppstoreOutlined, AuditOutlined, BankOutlined, CommentOutlined, FileExcelOutlined, FileSearchOutlined, FileTextOutlined,
  FileWordOutlined, FolderOpenOutlined, PlusOutlined, ReadOutlined, SearchOutlined, SolutionOutlined, TeamOutlined,
} from '@ant-design/icons';
import { Button, message } from 'antd';
import { openBackground } from '../legal/background/topics';
import { useEffect, useState } from 'react';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import LibrarySearchDialog from '../hub/LibrarySearchDialog';
import { TOOLS_CHANGED, hub } from '../hub/api';
import type { HubTool } from '../hub/api';
import QuestionnaireImport from './QuestionnaireImport';
import ShelfTool from './home/ShelfTool';
import AffidavitCard from './home/AffidavitCard';
import ClientPicker, { type PickerKind } from './home/ClientPicker';
import { openOfficeTool } from './home/officeTools';
import './home/shelf.css';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
  onOpenClient: (caseId: string) => void;
}

/**
 * Home screen: large pixel logo, two-tier gold title "אשף / התביעות", one line, and the tool shelf
 * (מדף כלים): the gateway to all the office's tools (docs/skills/hub/SKILL.md). Cards follow the
 * order of the work on a case; programs registered in Settings › כלים come after them.
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference, onOpenClient }: HomeScreenProps) {
  const [searchOpen, setSearchOpen] = useState(false);
  const [picker, setPicker] = useState<PickerKind | null>(null);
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
    <section className="home-screen home-shelf-screen" aria-label="מסך הבית">
      <div className="home-hero">
        <div className="home-logo"><AppLogo size={144} /></div>
        <h1 className="home-title">
          <span className="sr-only">אשף התביעות</span>
          <AppTitle idPrefix="cw-home" />
        </h1>
        <p className="home-tagline">מחשבון זכויות עובדים ומחולל כתבי תביעה</p>
      </div>

      <div className="tool-shelf" aria-label="מדף כלים">
        <ShelfTool icon={<TeamOutlined />} title="מנהל התיקים">
          <Button type="primary" icon={<PlusOutlined />} onClick={onNewCase}>לקוח חדש</Button>
          <Button icon={<FolderOpenOutlined />} onClick={onOpenCases}>תיקים שמורים</Button>
        </ShelfTool>
        <ShelfTool icon={<SolutionOutlined />} title="קליטת לקוחות">
          <QuestionnaireImport variant="shelf" onOpen={onOpenClient} />
          <Button icon={<CommentOutlined />} onClick={() => openOfficeTool('intake-chat')}>צ'אט הקליטה</Button>
        </ShelfTool>
        <ShelfTool icon={<FileWordOutlined />} title="כתב תביעה">
          <Button onClick={() => setPicker('claim')}>בחירת לקוח</Button>
        </ShelfTool>
        <ShelfTool icon={<FileExcelOutlined />} title="נספח חישובים">
          <Button onClick={() => setPicker('appendix')}>בחירת לקוח</Button>
        </ShelfTool>
        <ShelfTool icon={<AuditOutlined />} title="הכנה לתצהיר" wide>
          <AffidavitCard />
        </ShelfTool>

        <ShelfTool icon={<FileSearchOutlined />} title="ניתוח תיק">
          <Button onClick={() => openOfficeTool('case-analysis')}>פתיחה</Button>
        </ShelfTool>
        <ShelfTool icon={<FileTextOutlined />} title="מחולל כתבי טענות">
          <Button onClick={() => openOfficeTool('pleadings-generator')}>פתיחה</Button>
        </ShelfTool>
        <ShelfTool icon={<SearchOutlined />} title="חיפוש במאגר">
          <Button onClick={() => setSearchOpen(true)}>חיפוש</Button>
        </ShelfTool>
        <ShelfTool icon={<BankOutlined />} title="רקע נורמטיבי">
          <Button onClick={openBackground}>פתיחה</Button>
        </ShelfTool>
        <ShelfTool icon={<ReadOutlined />} title="מדריך">
          <Button onClick={onOpenReference}>פתיחה</Button>
        </ShelfTool>

        {tools.map((t) => (
          <ShelfTool key={t.id} icon={<AppstoreOutlined />} title={t.name}>
            <Button onClick={() => openTool(t.id)}>פתיחה</Button>
          </ShelfTool>
        ))}
      </div>

      {picker && <ClientPicker key={picker} kind={picker} onClose={() => setPicker(null)} />}
      <LibrarySearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} onOpenClient={onOpenClient} />
    </section>
  );
}
