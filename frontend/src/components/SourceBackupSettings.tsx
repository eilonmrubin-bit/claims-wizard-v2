/** Settings › עדכונים › גיבוי קוד התוכנה: where the weekly copy of the code and skills is kept, and when it was made. */
import { useEffect, useState } from 'react';
import { Button, Space, Spin } from 'antd';
import { CheckCircleOutlined, FolderOpenOutlined, FolderOutlined, SaveOutlined, WarningOutlined } from '@ant-design/icons';
import { displayDate } from '../hub/api';
import type { SettingsRow } from '../hub/SettingsRow';
import { NOT_DONE } from '../app/notify';

interface BackupStatus {
  folder: string;
  is_default: boolean;
  folder_exists: boolean;
  last_backup: string | null;
  next_backup: string | null;
  last_error: string | null;
  copies: { date: string; name: string }[];
  keep: number;
  running: boolean;
  scheduled: boolean;
  schedule_time: string;
}

async function call(url: string, method = 'GET'): Promise<BackupStatus> {
  const r = await fetch(url, { method });
  if (!r.ok) {
    let detail = NOT_DONE;
    try { detail = (await r.json()).detail ?? detail; } catch { /* keep the general message */ }
    throw new Error(typeof detail === 'string' ? detail : NOT_DONE);
  }
  return r.json() as Promise<BackupStatus>;
}

const BACKUP_HELP = (keep: number) => (
  <>
    בכל מוצאי שבת בשעה 22:00 נשמר עותק של קוד התוכנה ושל הסקילים (כללי החישוב והנוסח) כקובץ ZIP, גם כשהתוכנה סגורה.
    אם המחשב היה כבוי באותה שעה, הגיבוי נשמר בפתיחה הבאה של התוכנה. נשמרים {keep} העותקים האחרונים. אין בגיבוי נתוני לקוחות.
  </>
);

export default function SourceBackupSettings({ Row, canOpenFolder }: { Row: SettingsRow; canOpenFolder: boolean }) {
  const [status, setStatus] = useState<BackupStatus | null>(null);
  const [busy, setBusy] = useState<'run' | 'pick' | null>(null);
  const [error, setError] = useState('');

  useEffect(() => { call('/source-backup').then(setStatus).catch(() => setStatus(null)); }, []);

  const act = async (kind: 'run' | 'pick', url: string) => {
    setBusy(kind);
    setError('');
    try {
      setStatus(await call(url, 'POST'));
    } catch (e) {
      setError(e instanceof Error ? e.message : NOT_DONE);
      call('/source-backup').then(setStatus).catch(() => undefined);
    } finally {
      setBusy(null);
    }
  };
  const openFolder = () => { fetch('/source-backup/open-folder', { method: 'POST' }).catch(() => undefined); };

  const last = status?.last_backup ? displayDate(status.last_backup) : '';
  const shownError = error || (status?.last_error ?? '');
  let result: React.ReactNode;
  if (busy === 'run' || status?.running) result = <span><Spin size="small" /> מגבה…</span>;
  else if (shownError) result = <span className="upd-status upd-warn"><WarningOutlined /> {shownError}</span>;
  else if (last) result = <span className="upd-status upd-ok"><CheckCircleOutlined /> הגיבוי האחרון נשמר בתאריך {last}. הגיבוי הבא: מוצאי שבת {displayDate(status?.next_backup)}, בשעה {status?.schedule_time}.</span>;
  else result = <span className="upd-status">עדיין לא נשמר גיבוי.</span>;

  return (
    <>
      <h3>גיבוי קוד התוכנה</h3>
      <Row
        title="תיקיית הגיבוי"
        help={BACKUP_HELP(status?.keep ?? 4)}
        value={<span className="set-path" dir="ltr">{status?.folder ?? '…'}</span>}
      >
        <Space size={8}>
        <Button icon={<FolderOpenOutlined />} onClick={openFolder} disabled={!canOpenFolder || !status}>
          פתח תיקייה
        </Button>
        <Button icon={<FolderOutlined />} onClick={() => act('pick', '/source-backup/pick-folder')} disabled={!canOpenFolder || busy !== null}>
          החלף תיקייה
        </Button>
        </Space>
      </Row>
      <Row title="גיבוי עכשיו" help="מוריד עותק עדכני מיד, בלי לחכות לשבוע. דרוש חיבור לאינטרנט.">
        <Button icon={<SaveOutlined />} onClick={() => act('run', '/source-backup/run')} disabled={busy !== null || !!status?.running}>
          גבה עכשיו
        </Button>
      </Row>
      <div className="upd-result" role="status">{result}</div>
    </>
  );
}
