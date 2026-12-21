/** Settings › מאגר: the folders the library reads (e.g. the office's client folders), and its state. */
import { useEffect, useState } from 'react';
import { Button, Input, message } from 'antd';
import { FolderAddOutlined, FolderOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { displayDate, hub } from './api';
import type { LibraryRoot, LibraryStatus } from './api';
import type { SettingsRow } from './SettingsRow';
import { questionnaireInbox } from '../components/questionnaireInbox';
import './hub.css';

export default function LibrarySettings({ Row }: { Row: SettingsRow }) {
  const [roots, setRoots] = useState<LibraryRoot[]>([]);
  const [status, setStatus] = useState<LibraryStatus | null>(null);
  const [typed, setTyped] = useState('');
  const [lp, setLp] = useState<{ path: string; exists: boolean } | null>(null);
  const [lpPath, setLpPath] = useState('');
  const [checking, setChecking] = useState(false);
  const [qPath, setQPath] = useState('');
  const [qState, setQState] = useState<{ path: string; exists: boolean } | null>(null);

  const loadStatus = () => hub.status().then(setStatus).catch(() => setStatus(null));
  useEffect(() => {
    hub.roots().then(setRoots).catch(() => message.error('טעינת התיקיות נכשלה'));
    loadStatus();
    hub.lawpalace().then((r) => { setLp(r); setLpPath(r.path); }).catch(() => setLp(null));
    questionnaireInbox.list().then((r) => { setQState(r); setQPath(r.path); }).catch(() => setQState(null));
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

  const saveQPath = async (path: string) => {
    try {
      const r = await questionnaireInbox.setPath(path);
      setQState(r);
      setQPath(r.path);
      if (r.path && !r.exists) message.warning('התיקייה לא נמצאת במחשב.');
      else if (r.path) message.success(`התיקייה נשמרה. נמצאו בה ${r.items.length} שאלונים.`);
    } catch (e) {
      message.error((e as Error).message);
    }
  };
  const pickQ = async () => {
    try {
      const p = await hub.pick('folder');
      if (p) saveQPath(p);
    } catch (e) { message.error((e as Error).message); }
  };

  const checkLp = async () => {
    setChecking(true);
    try {
      if (lpPath.trim() && lpPath.trim() !== lp?.path) setLp(await hub.saveLawpalace(lpPath.trim()));
      const r = await hub.checkLawpalace();
      message.success(`הבדיקה הסתיימה: ${r.tables} טבלאות. הדוח נשמר בשולחן העבודה.`);
    } catch (e) {
      message.error((e as Error).message);
    } finally {
      setChecking(false);
    }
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
      <Row
        title="תיקיית השאלונים"
        help={(
          <>
            התיקייה בדרייב שאליה נשמרים שאלוני הקליטה, כפי שהיא מופיעה במחשב דרך Google Drive (למשל
            <span dir="ltr">{'G:\\האחסון שלי\\תיקים חדשים להכנה'}</span>). האשף קורא ממנה את השאלונים ומציג ברשימת הלקוחות, בכפתור
            <b> שאלונים חדשים</b>, את אלה שעוד לא נקלטו. האשף כותב בתיקיית הלקוח רק את הקובץ "סטטוס באשף.txt", כדי שנסרין תראה מה נקלט ומה חסר.
          </>
        )}
        stacked
      >
        <div className="hub-add">
          <Button icon={<FolderOutlined />} onClick={pickQ}>בחירת תיקייה</Button>
          <Input
            dir="ltr"
            value={qPath}
            placeholder="או הדבקת נתיב תיקייה"
            status={qState && qState.path && !qState.exists && qPath === qState.path ? 'warning' : undefined}
            onChange={(e) => setQPath(e.target.value)}
            onPressEnter={() => saveQPath(qPath)}
          />
          <Button disabled={qPath.trim() === (qState?.path ?? '')} onClick={() => saveQPath(qPath)}>שמירה</Button>
        </div>
      </Row>
      <Row
        title="היכל המשפט"
        help={(
          <>
            זו התיקייה שבה מותקן היכל המשפט. תיקיית המסמכים שלו נכנסת למאגר מעצמה, והאשף קורא ממסד הנתונים שלו את שמות
            הלקוחות והתיקים כדי שהחיפוש ימצא אותם. הקריאה נעשית במחשב בלבד ובקריאה בלבד, והיכל המשפט לא משתנה.{' '}
            <b>בדיקת מבנה</b> שומרת בשולחן העבודה את הקובץ "בדיקת היכל המשפט", ובו רק שמות של טבלאות ועמודות וספירות,
            בלי שום פרט של לקוח.
          </>
        )}
        stacked
      >
        <div className="hub-add">
          <Input
            dir="ltr"
            value={lpPath}
            status={lp && !lp.exists && lpPath === lp.path ? 'warning' : undefined}
            onChange={(e) => setLpPath(e.target.value)}
          />
          <Button icon={<SearchOutlined />} loading={checking} disabled={!lpPath.trim()} onClick={checkLp}>
            בדיקת מבנה
          </Button>
        </div>
      </Row>
    </>
  );
}
