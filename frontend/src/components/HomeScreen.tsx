import { useEffect, type ReactNode } from 'react';
import { Button } from 'antd';
import {
  AuditOutlined, BankOutlined, FileExcelOutlined, FileWordOutlined,
  FolderOpenOutlined, PlusOutlined, ReadOutlined, TeamOutlined,
} from '@ant-design/icons';
import { openBackground } from '../legal/background/topics';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import AffidavitDrop from './home/AffidavitDrop';

interface HomeScreenProps {
  onNewCase: () => void;
  onOpenCases: () => void;
  onOpenReference: () => void;
}

function Tool({ icon, title, text, children, wide }: { icon: ReactNode; title: string; text?: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className={`shelf-tool${wide ? ' shelf-tool-wide' : ''}`} aria-label={title}>
      <header className="shelf-tool-head">
        <span className="shelf-tool-icon">{icon}</span>
        <h2 className="shelf-tool-title">{title}</h2>
      </header>
      {text && <p className="shelf-tool-text">{text}</p>}
      <div className="shelf-tool-body">{children}</div>
    </section>
  );
}

/**
 * Home screen: logo + two-tier title, then the tool shelf (MOCKUP).
 */
export default function HomeScreen({ onNewCase, onOpenCases, onOpenReference }: HomeScreenProps) {
  useEffect(() => { window.scrollTo(0, 0); }, []);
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

      <div className="tool-shelf">
        <Tool icon={<TeamOutlined />} title="לקוחות ותיקים" text="פתיחת לקוח חדש או המשך עבודה על לקוח שמור.">
          <Button type="primary" size="large" icon={<PlusOutlined />} onClick={onNewCase}>לקוח חדש</Button>
          <Button size="large" icon={<FolderOpenOutlined />} onClick={onOpenCases}>תיקים שמורים</Button>
        </Tool>
        <Tool icon={<FileWordOutlined />} title="כתב תביעה" text="הפקת כתב תביעה בוורד מתוך לקוח שחושב.">
          <Button size="large" onClick={onOpenCases}>בחירת לקוח</Button>
        </Tool>
        <Tool icon={<FileExcelOutlined />} title="נספחי חישובים" text="נספח חישובים לכתב התביעה ופירוט יומי לשלב התצהירים, באקסל.">
          <Button size="large" onClick={onOpenCases}>בחירת לקוח</Button>
        </Tool>
        <Tool icon={<AuditOutlined />} title="הכנה לתצהיר" wide>
          <AffidavitDrop />
        </Tool>
        <Tool icon={<BankOutlined />} title="רקע נורמטיבי" text="פסקי דין, חוקים וצווי הרחבה, מסודרים לפי רכיבי התביעה.">
          <Button size="large" onClick={openBackground}>פתיחה</Button>
        </Tool>
        <Tool icon={<ReadOutlined />} title="מדריך" text="הוראות שימוש בתוכנה, שלב אחר שלב.">
          <Button size="large" onClick={onOpenReference}>פתיחה</Button>
        </Tool>
      </div>
    </section>
  );
}
