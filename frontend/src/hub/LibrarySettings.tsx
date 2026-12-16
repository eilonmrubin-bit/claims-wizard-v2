/** Settings › מאגר: the folders the library reads (e.g. the office's client folders), and its state. */
import { useEffect, useState } from 'react';
import { Button, Input, message } from 'antd';
import { FolderAddOutlined, FolderOutlined, ReloadOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { displayDate, hub } from './api';
import type { LibraryRoot, LibraryStatus } from './api';
import type { SettingsRow } from './SettingsRow';
import './hub.css';

export default function LibrarySettings({ Row }: { Row: SettingsRow }) {
  const [roots, setRoots] = useState<LibraryRoot[]>([]);
  const [status, setStatus] = useState<LibraryStatus | null>(null);
  const [typed, setTyped] = useState('');

  const loadStatus = () => hub.status().then(setStatus).catch(() => setStatus(null));
  useEffect(() => {
    hub.roots().then(setRoots).catch(() => message.error('טעינת התיקיות נכשלה'));
    loadStatus();
  }, []);
  useEffect(() => {
    if (!status?.running) return;
    const t = setInterval(loadStatus, 2000);
    return () => clearInterval(t);
  }, [status?.running]);

  const save = async (paths: string[]) => {
    try {
      setRoots(await hub.saveRoots(paths.map((path) => ({ path }))));
      setTyped('');
      setTimeout(loadStatus, 300);
    } catch (e) {
      message.error((e as Error).message);
    }
  };
  const add = (path: string | null) => {
    const p = path?.trim();
    if (p && !roots.some((r) => r.path === p)) save([...roots.map((r) => r.path), p]);
  };
  const pick = async () => {
    try { add(await hub.pick('folder')); } catch (e) { message.error((e as Error).message); }
  };

  return (
    <>
      <h3>מאגר</h3>
      <Row
        title="תיקיות המאגר"
        help="המאגר קורא את המסמכים שבתיקיות האלה ובכל תיקיות המשנה שלהן, כדי שאפשר יהיה לחפש בהם. הקבצים לא זזים ולא משתנים, ושום דבר לא יוצא מהמחשב. הלקוחות של אשף התביעות נכללים תמיד."
        stacked
      >
        {roots.length > 0 && (
          <ul className="hub-list">
            {roots.map((r) => (
              <li key={r.path}>
                <FolderOutlined />
                <span className="hub-list-main">
                  <span className={`hub-list-path${r.exists ? '' : ' is-missing'}`} dir="ltr">{r.path}</span>
                  {!r.exists && <span className="is-missing">התיקייה לא נמצאת</span>}
                </span>
                <DeleteItemButton
                  confirm
                  ariaLabel={`הסרת התיקייה ${r.path}`}
                  onDelete={() => save(roots.filter((x) => x.path !== r.path).map((x) => x.path))}
                >
                  הסר
                </DeleteItemButton>
              </li>
            ))}
          </ul>
        )}
        <div className="hub-add">
          <Button icon={<FolderAddOutlined />} onClick={pick}>בחירת תיקייה</Button>
          <Input
            dir="ltr"
            placeholder="או הדבקת נתיב תיקייה"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            onPressEnter={() => add(typed)}
          />
          <Button disabled={!typed.trim()} onClick={() => add(typed)}>הוסף</Button>
        </div>
      </Row>
      <Row
        title="מצב המאגר"
        value={status && (status.running
          ? 'המאגר מתעדכן…'
          : `לקוחות: ${status.clients.toLocaleString('he-IL')}. מסמכים: ${status.documents.toLocaleString('he-IL')}${status.last_indexed ? `. עודכן ב-${displayDate(status.last_indexed)}` : ''}.`)}
      >
        <Button icon={<ReloadOutlined />} disabled={status?.running} onClick={async () => { await hub.refresh().catch(() => null); loadStatus(); }}>
          עדכון המאגר
        </Button>
      </Row>
    </>
  );
}
