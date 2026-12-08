import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Button, Modal, Segmented, Switch, message } from 'antd';
import {
  BgColorsOutlined,
  FolderOpenOutlined,
  InfoCircleOutlined,
  DesktopOutlined,
  FileTextOutlined,
  QuestionCircleOutlined,
  UndoOutlined,
} from '@ant-design/icons';
import { usePreferences } from '../preferences';
import type { Preferences } from '../preferences';

interface Info {
  app_version: string;
  cases_dir: string;
  can_open_folder: boolean;
}

type SectionKey = 'look' | 'cases' | 'help' | 'window' | 'about';

const SECTIONS: { key: SectionKey; title: string; icon: ReactNode }[] = [
  { key: 'look', title: 'מראה', icon: <BgColorsOutlined /> },
  { key: 'cases', title: 'עבודה עם תיקים', icon: <FileTextOutlined /> },
  { key: 'help', title: 'הסברים', icon: <QuestionCircleOutlined /> },
  { key: 'window', title: 'חלון התוכנה', icon: <DesktopOutlined /> },
  { key: 'about', title: 'מידע', icon: <InfoCircleOutlined /> },
];

/** One setting: name and a short explanation on the start side, the control on the end side. */
function Row({ title, help, children }: { title: string; help?: ReactNode; children: ReactNode }) {
  return (
    <div className="set-row">
      <div className="set-text">
        <div className="set-title">{title}</div>
        {help && <div className="set-help">{help}</div>}
      </div>
      <div className="set-control">{children}</div>
    </div>
  );
}

/** Program settings. Every change is saved at once; window settings apply from the next start. */
export default function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { prefs, update, reset } = usePreferences();
  const [section, setSection] = useState<SectionKey>('look');
  const [info, setInfo] = useState<Info | null>(null);

  useEffect(() => {
    if (!open || info) return;
    fetch('/preferences/info')
      .then((r) => r.json())
      .then(setInfo)
      .catch(() => setInfo(null));
  }, [open, info]);

  const set = async (changes: Partial<Preferences>, note?: string) => {
    const ok = await update(changes);
    if (!ok) message.error('לא הצלחתי לשמור את ההגדרה');
    else if (note) message.info(note);
  };

  const openFolder = async () => {
    const r = await fetch('/preferences/open-cases-folder', { method: 'POST' }).catch(() => null);
    if (!r?.ok) message.error('לא הצלחתי לפתוח את התיקייה');
  };

  const confirmReset = () =>
    Modal.confirm({
      title: 'שחזור ברירות המחדל',
      content: 'כל ההגדרות יחזרו למצב ההתחלתי. התיקים השמורים לא ישתנו.',
      okText: 'שחזר',
      cancelText: 'ביטול',
      onOk: async () => {
        if (await reset()) message.success('ההגדרות שוחזרו');
        else message.error('לא הצלחתי לשחזר את ההגדרות');
      },
    });

  return (
    <Modal
      open={open}
      onCancel={onClose}
      title="הגדרות"
      width={780}
      className="settings-dialog"
      footer={
        <div className="set-footer">
          <Button icon={<UndoOutlined />} onClick={confirmReset}>שחזור ברירות המחדל</Button>
          <span className="set-footer-note">כל שינוי נשמר מיד</span>
          <Button type="primary" onClick={onClose}>סגור</Button>
        </div>
      }
    >
      <div className="set-layout">
        <nav className="set-nav" aria-label="קטגוריות הגדרות">
          {SECTIONS.map((s) => (
            <button
              key={s.key}
              type="button"
              className={`set-nav-item${section === s.key ? ' is-active' : ''}`}
              aria-current={section === s.key ? 'page' : undefined}
              onClick={() => setSection(s.key)}
            >
              {s.icon}
              <span>{s.title}</span>
            </button>
          ))}
        </nav>

        <div className="set-panel" key={section}>
          {section === 'look' && (
            <>
              <h3>מראה</h3>
              <Row title="ערכת צבעים" help="״לפי Windows״ עובר לבד בין בהיר לכהה לפי הגדרת המחשב.">
                <Segmented
                  value={prefs.theme}
                  onChange={(v) => set({ theme: v as Preferences['theme'] })}
                  options={[
                    { value: 'light', label: 'בהיר' },
                    { value: 'dark', label: 'כהה' },
                    { value: 'system', label: 'לפי Windows' },
                  ]}
                />
              </Row>
              <Row title="גודל תצוגה" help="מגדיל או מקטין את כל הטקסט והכפתורים בתוכנה.">
                <Segmented
                  value={prefs.ui_scale}
                  onChange={(v) => set({ ui_scale: v as Preferences['ui_scale'] })}
                  options={[90, 100, 110, 125, 150].map((n) => ({ value: n, label: `${n}%` }))}
                />
              </Row>
              <Row title="אנימציות" help="תנועות קטנות במעבר בין מסכים. אפשר לכבות אם הן מפריעות או מאטות.">
                <Switch
                  checked={prefs.motion === 'on'}
                  onChange={(on) => set({ motion: on ? 'on' : 'off' })}
                  checkedChildren="פעילות"
                  unCheckedChildren="כבויות"
                />
              </Row>
            </>
          )}

          {section === 'cases' && (
            <>
              <h3>עבודה עם תיקים</h3>
              <Row title="מסך פתיחה" help="המסך שמופיע כשפותחים את התוכנה.">
                <Segmented
                  value={prefs.start_screen}
                  onChange={(v) => set({ start_screen: v as Preferences['start_screen'] })}
                  options={[
                    { value: 'home', label: 'מסך הבית' },
                    { value: 'list', label: 'רשימת התיקים' },
                  ]}
                />
              </Row>
              <Row title="שמירה אוטומטית" help="התיק נשמר לבד זמן קצר אחרי כל שינוי. כשהיא כבויה שומרים עם Ctrl+S או בכפתור ״שמור״.">
                <Switch
                  checked={prefs.autosave}
                  onChange={(on) => set({ autosave: on })}
                  checkedChildren="פעילה"
                  unCheckedChildren="כבויה"
                />
              </Row>
              <Row title="זמן עד שמירה אוטומטית" help="כמה זמן אחרי השינוי האחרון התיק נשמר.">
                <Segmented
                  disabled={!prefs.autosave}
                  value={prefs.autosave_delay}
                  onChange={(v) => set({ autosave_delay: v as Preferences['autosave_delay'] })}
                  options={[
                    { value: 3, label: '3 שניות' },
                    { value: 10, label: '10 שניות' },
                    { value: 30, label: '30 שניות' },
                  ]}
                />
              </Row>
              <Row title="אזהרה על שינויים שלא נשמרו" help="שאלה לפני יציאה מתיק כשיש בו שינויים שעוד לא נשמרו.">
                <Switch
                  checked={prefs.confirm_unsaved}
                  onChange={(on) => set({ confirm_unsaved: on })}
                  checkedChildren="פעילה"
                  unCheckedChildren="כבויה"
                />
              </Row>
              <Row
                title="תיקיית התיקים"
                help={<span className="set-path" dir="ltr">{info?.cases_dir ?? '…'}</span>}
              >
                <Button icon={<FolderOpenOutlined />} onClick={openFolder} disabled={!info?.can_open_folder}>
                  פתח תיקייה
                </Button>
              </Row>
            </>
          )}

          {section === 'help' && (
            <>
              <h3>הסברים</h3>
              <Row
                title="פתיחת הסברי ״?״"
                help="בריחוף: ההסבר נפתח כשהעכבר עומד על סימן השאלה, ולחיצה משאירה אותו פתוח. בלחיצה בלבד: נפתח רק כשלוחצים."
              >
                <Segmented
                  value={prefs.help_mode}
                  onChange={(v) => set({ help_mode: v as Preferences['help_mode'] })}
                  options={[
                    { value: 'hover', label: 'בריחוף' },
                    { value: 'click', label: 'בלחיצה בלבד' },
                  ]}
                />
              </Row>
            </>
          )}

          {section === 'window' && (
            <>
              <h3>חלון התוכנה</h3>
              <Row title="פתיחת החלון" help="נכנס לתוקף בפתיחה הבאה של התוכנה. ממסך מלא יוצאים במקש F11.">
                <Segmented
                  value={prefs.window_mode}
                  onChange={(v) => set({ window_mode: v as Preferences['window_mode'] }, 'ייכנס לתוקף בפתיחה הבאה של התוכנה')}
                  options={[
                    { value: 'maximized', label: 'מוגדל' },
                    { value: 'fullscreen', label: 'מסך מלא' },
                    { value: 'window', label: 'חלון רגיל' },
                  ]}
                />
              </Row>
            </>
          )}

          {section === 'about' && (
            <>
              <h3>מידע</h3>
              <Row title="גרסה">
                <span className="set-value" dir="ltr">{info?.app_version ?? '…'}</span>
              </Row>
              <Row title="קיצורי מקלדת">
                <span className="set-value">Ctrl+S שמירה · Ctrl+Z ביטול · Ctrl+Y ביצוע שוב · F11 מסך מלא</span>
              </Row>
            </>
          )}
        </div>
      </div>
    </Modal>
  );
}
