import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Button, Modal, Segmented, Slider, Switch, message } from 'antd';
import {
  BarChartOutlined,
  BgColorsOutlined,
  FolderOpenOutlined,
  CloudSyncOutlined,
  DesktopOutlined,
  FileTextOutlined,
  QuestionCircleOutlined,
  UndoOutlined,
} from '@ant-design/icons';
import ShortcutTable from './ShortcutTable';
import UpdatesSettings from './UpdatesSettings';
import { KeyboardGlyph } from './StatusGlyph';
import { UI_SCALE_MAX, UI_SCALE_MIN, UI_SCALE_STEP, usePreferences, useThemePreference } from '../preferences';
import type { Preferences } from '../preferences';

interface Info {
  app_version: string;
  cases_dir: string;
  can_open_folder: boolean;
}

type SectionKey = 'look' | 'cases' | 'results' | 'help' | 'window' | 'keys' | 'updates';

const SECTIONS: { key: SectionKey; title: string; icon: ReactNode }[] = [
  { key: 'look', title: 'מראה', icon: <BgColorsOutlined /> },
  { key: 'cases', title: 'תיקים', icon: <FileTextOutlined /> },
  { key: 'results', title: 'תוצאות', icon: <BarChartOutlined /> },
  { key: 'help', title: 'עזרה', icon: <QuestionCircleOutlined /> },
  { key: 'window', title: 'חלון', icon: <DesktopOutlined /> },
  { key: 'keys', title: 'קיצורי מקלדת', icon: <KeyboardGlyph /> },
  { key: 'updates', title: 'עדכונים', icon: <CloudSyncOutlined /> },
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
  const { prefs, update, reset, preview } = usePreferences();
  const themeChoice = useThemePreference();
  const [section, setSection] = useState<SectionKey>('look');
  const [info, setInfo] = useState<Info | null>(null);

  useEffect(() => {
    if (!open || info) return;
    fetch('/preferences/info')
      .then((r) => r.json())
      .then(setInfo)
      .catch(() => setInfo(null));
  }, [open, info]);

  const set = async (changes: Partial<Preferences>) => {
    if (!(await update(changes))) message.error('השמירה נכשלה');
  };

  const openFolder = async () => {
    const r = await fetch('/preferences/open-cases-folder', { method: 'POST' }).catch(() => null);
    if (!r?.ok) message.error('פתיחת התיקייה נכשלה');
  };

  const confirmReset = () =>
    Modal.confirm({
      title: 'לשחזר את ברירות המחדל?',
      okText: 'שחזר',
      cancelText: 'ביטול',
      onOk: async () => {
        if (await reset()) message.success('שוחזר');
        else message.error('השחזור נכשל');
      },
    });

  return (
    <Modal
      open={open}
      onCancel={onClose}
      closable={{ 'aria-label': 'סגור' }}
      title="הגדרות"
      width={780}
      className="settings-dialog"
      footer={
        <div className="set-footer">
          <Button icon={<UndoOutlined />} onClick={confirmReset}>שחזור ברירות מחדל</Button>
          <span className="set-footer-note" />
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
              <Row title="ערכת נושא">
                <Segmented
                  value={themeChoice}
                  onChange={(v) => set({ theme: v as Preferences['theme'] })}
                  options={[
                    { value: 'light', label: 'בהיר' },
                    { value: 'dark', label: 'כהה' },
                    { value: 'system', label: 'ברירת מחדל של המערכת' },
                  ]}
                />
              </Row>
              <Row title="גודל תצוגה" help="גם Ctrl + גלגלת העכבר.">
                <div className="scale-control">
                  <Slider
                    min={UI_SCALE_MIN}
                    max={UI_SCALE_MAX}
                    step={UI_SCALE_STEP}
                    value={prefs.ui_scale}
                    marks={{ [UI_SCALE_MIN]: `${UI_SCALE_MIN}%`, 100: '100%', [UI_SCALE_MAX]: `${UI_SCALE_MAX}%` }}
                    tooltip={{ formatter: (v) => `${v}%` }}
                    onChange={(v) => preview({ ui_scale: v })}
                    onChangeComplete={(v) => set({ ui_scale: v })}
                  />
                  <span className="scale-value" dir="ltr">{prefs.ui_scale}%</span>
                  <Button size="small" disabled={prefs.ui_scale === 100} onClick={() => set({ ui_scale: 100 })}>
                    ברירת מחדל
                  </Button>
                </div>
              </Row>
              <Row title="אנימציות">
                <Switch
                  checked={prefs.motion === 'on'}
                  onChange={(on) => set({ motion: on ? 'on' : 'off' })}
                />
              </Row>
            </>
          )}

          {section === 'cases' && (
            <>
              <h3>תיקים</h3>
              <Row title="מסך פתיחה">
                <Segmented
                  value={prefs.start_screen}
                  onChange={(v) => set({ start_screen: v as Preferences['start_screen'] })}
                  options={[
                    { value: 'home', label: 'מסך הבית' },
                    { value: 'list', label: 'תיקים שמורים' },
                  ]}
                />
              </Row>
              <Row title="שמירה אוטומטית">
                <Switch
                  checked={prefs.autosave}
                  onChange={(on) => set({ autosave: on })}
                />
              </Row>
              <Row title="השהיית שמירה אוטומטית">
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
              <Row title="אזהרה ביציאה ללא שמירה">
                <Switch
                  checked={prefs.confirm_unsaved}
                  onChange={(on) => set({ confirm_unsaved: on })}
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

          {section === 'results' && (
            <>
              <h3>תוצאות</h3>
              <Row title="סכומי ביניים בסיכום" help="בכרטיס סיכום התביעה: הסכום לפני התיישנות, הסכום שהתיישן וקיזוז הפרשות המעסיק, גם כשהם אפס. כבוי: מוצגים רק כשהם מפחיתים מהסכום.">
                <Switch checked={prefs.show_all_totals} onChange={(on) => set({ show_all_totals: on })} />
              </Row>
              <Row title="עמודות ללא סכומים" help="בכל טבלאות התוצאות: עמודות שאין בהן נתונים או שכל ערכיהן אפס, למשל התיישנות, ניכוי מעסיק ומינימום. כבוי: מוצגות רק כשיש בהן נתון.">
                <Switch checked={prefs.show_empty_columns} onChange={(on) => set({ show_empty_columns: on })} />
              </Row>
              <Row title="מועד ההתיישנות ללא הקפאה" help="בכרטיס ההתיישנות, כשיש הקפאה: קו מקווקו במועד שבו הייתה מתחילה התקופה הנתבעת אילו לא היו הקפאות.">
                <Switch checked={prefs.show_base_limitation} onChange={(on) => set({ show_base_limitation: on })} />
              </Row>
              <Row title="כרטיס התיישנות כשלא חלה התיישנות" help="ציר ההתיישנות והשפעתה על כל זכות, גם כשלא התיישן דבר. כבוי: בכרטיס מוצגת רק הסיבה.">
                <Switch checked={prefs.show_unaffected_limitation} onChange={(on) => set({ show_unaffected_limitation: on })} />
              </Row>
            </>
          )}

          {section === 'help' && (
            <>
              <h3>עזרה</h3>
              <Row title="פתיחת כלי העזרה">
                <Segmented
                  value={prefs.help_mode}
                  onChange={(v) => set({ help_mode: v as Preferences['help_mode'] })}
                  options={[
                    { value: 'hover', label: 'בריחוף' },
                    { value: 'click', label: 'בלחיצה' },
                  ]}
                />
              </Row>
            </>
          )}

          {section === 'window' && (
            <>
              <h3>חלון</h3>
              <Row title="מצב חלון בהפעלה" help="יחול בהפעלה הבאה">
                <Segmented
                  value={prefs.window_mode}
                  onChange={(v) => set({ window_mode: v as Preferences['window_mode'] })}
                  options={[
                    { value: 'maximized', label: 'מוגדל' },
                    { value: 'fullscreen', label: 'מסך מלא' },
                    { value: 'window', label: 'רגיל' },
                  ]}
                />
              </Row>
            </>
          )}

          {section === 'keys' && (
            <>
              <h3>קיצורי מקלדת</h3>
              <ShortcutTable />
            </>
          )}

          {section === 'updates' && <UpdatesSettings version={info?.app_version} Row={Row} />}
        </div>
      </div>
    </Modal>
  );
}
