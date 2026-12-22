/** Settings › רשת: the connection to the office's shared folder, and the sync (upload only). */
import { useEffect, useState } from 'react';
import { Button, Spin } from 'antd';
import ComputerNameRow from './ComputerNameRow';
import OfficeFolderDialog from './OfficeFolderDialog';
import SyncButton from './SyncButton';
import { CONNECTION_TEXT, fetchSyncSettings, lastSyncText } from './officeSync';
import type { ConnectionStatus, SyncSettings } from './officeSync';

export default function NetworkSettings({ Row }: {
  Row: React.FC<{ title: string; help?: React.ReactNode; value?: React.ReactNode; children: React.ReactNode }>;
}) {
  const [settings, setSettings] = useState<SyncSettings | null>(null);
  const [path, setPath] = useState<string | null>(null);
  const [status, setStatus] = useState<ConnectionStatus | null>(null); // null = being checked
  const [dialog, setDialog] = useState(false);
  const [round, setRound] = useState(0); // each check of the connection

  useEffect(() => {
    let current = true;
    fetchSyncSettings().then((s) => { if (current) setSettings(s); }).catch(() => undefined);
    fetch('/cases/sync/status').then((r) => r.json()).catch(() => null).then((found) => {
      if (!current) return;
      setStatus(found?.status ?? 'disconnected');
      setPath(found?.path ?? null);
    });
    return () => { current = false; };
  }, [round]);

  const load = () => setRound((n) => n + 1);
  const recheck = () => { setStatus(null); load(); };

  return (
    <>
      <h3>רשת</h3>
      <Row
        title="חיבור לרשת המשרד"
        help="מראה אם המחשב מגיע עכשיו לתיקיית המשרד. כשכתוב לא מחובר, יש לבדוק שהמחשב מחובר לרשת המשרד ושהמחשב שבו נמצאת התיקייה דלוק, וללחוץ על בדיקה."
        value={
          <span role="status" className={`net-status is-${status ?? 'checking'}`}>
            {status ? CONNECTION_TEXT[status] : <><Spin size="small" /> בודק…</>}
          </span>
        }
      >
        <Button onClick={recheck} disabled={!status}>בדיקה</Button>
      </Row>
      <ComputerNameRow Row={Row} />
      {settings && !settings.available && (
        <Row
          title="תיקיית המשרד"
          help="המחשב הזה שומר את הלקוחות ישירות בתיקייה הזו. משנים אותה בהגדרות › לקוחות › תיקיית הלקוחות."
          value={<span className="set-path" dir="ltr">{path ?? '…'}</span>}
        >
          {null}
        </Row>
      )}
      {settings?.available && (
        <>
          <Row
            title="תיקיית המשרד"
            help="למחשב נייד שעובד גם מחוץ למשרד. כאן קובעים את מיקום התיקייה המשותפת שבה המשרד שומר את הלקוחות. אם התיקייה האחרונה במיקום עדיין לא קיימת, התוכנה יוצרת אותה."
            value={<span className="set-path" dir={settings.main ? 'ltr' : undefined}>{settings.main || 'לא נקבעה'}</span>}
          >
            <Button onClick={() => setDialog(true)}>שינוי</Button>
          </Row>
          <Row
            title="סנכרון לקוחות"
            help="מעלה לתיקיית המשרד את הלקוחות החדשים ואת הלקוחות שהשתנו במחשב הזה. הסנכרון רק מעלה: הלקוחות שבמחשב הזה לא משתנים ולא נמחקים. כשלקוח מוחלף במשרד, הגרסה הקודמת שלו נשמרת בתיקייה גרסאות קודמות."
            value={lastSyncText(settings)}
          >
            <SyncButton primary disabled={status !== 'connected'} onDone={load} />
          </Row>
        </>
      )}
      {dialog && <OfficeFolderDialog open current={settings?.main ?? ''} onClose={() => setDialog(false)} onChanged={recheck} />}
    </>
  );
}
