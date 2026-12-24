import { useEffect, useId, useState } from 'react';
import type { ReactNode } from 'react';
import { Button, Modal, Segmented, Select, Slider, Space, Switch, message } from 'antd';
import {
  BankOutlined,
  BarChartOutlined,
  DatabaseOutlined,
  BgColorsOutlined,
  FolderOpenOutlined,
  CloudSyncOutlined,
  ClusterOutlined,
  DesktopOutlined,
  FileProtectOutlined,
  FileTextOutlined,
  QuestionCircleOutlined,
  UndoOutlined,
} from '@ant-design/icons';
import ShortcutTable, { Keys } from './ShortcutTable';
import AmountInput from './AmountInput';
import { HelpLabel } from './Help';
import { LabelIdContext, linkControl } from './fieldLabel';
import FontPicker from './FontPicker';
import CasesFolderDialog from './CasesFolderDialog';
import NetworkSettings from './NetworkSettings';
import UpdatesSettings from './UpdatesSettings';
import { KeyboardGlyph } from './StatusGlyph';
import OfficeSettings from '../hub/OfficeSettings';
import LibrarySettings from '../hub/LibrarySettings';
import { UI_SCALE_MAX, UI_SCALE_MIN, UI_SCALE_STEP, DEFAULT_PREFERENCES, usePreferences, useThemePreference } from '../preferences';
import type { Preferences } from '../preferences';
import { HOLIDAYS } from '../app/holidayWork';
import type { HolidayId } from '../types';
import { TRY_AGAIN, showError } from '../app/notify';

interface Info {
  app_version: string;
  cases_dir: string;
  cases_dir_shared?: boolean;
  can_open_folder: boolean;
}

type SectionKey = 'look' | 'cases' | 'results' | 'claim' | 'office' | 'network' | 'library' | 'help' | 'window' | 'keys' | 'updates';

const SECTIONS: { key: SectionKey; title: string; icon: ReactNode }[] = [
  { key: 'look', title: 'מראה', icon: <BgColorsOutlined /> },
  { key: 'cases', title: 'לקוחות', icon: <FileTextOutlined /> },
  { key: 'results', title: 'תוצאות', icon: <BarChartOutlined /> },
  { key: 'claim', title: 'כתב תביעה', icon: <FileProtectOutlined /> },
  { key: 'office', title: 'משרד', icon: <BankOutlined /> },
  { key: 'network', title: 'רשת', icon: <ClusterOutlined /> },
  { key: 'library', title: 'מאגר מקומי', icon: <DatabaseOutlined /> },
  { key: 'help', title: 'עזרה', icon: <QuestionCircleOutlined /> },
  { key: 'window', title: 'חלון', icon: <DesktopOutlined /> },
  { key: 'keys', title: 'קיצורי מקלדת', icon: <KeyboardGlyph /> },
  { key: 'updates', title: 'עדכונים', icon: <CloudSyncOutlined /> },
];

/** One setting: name with its "?" on the start side, the control on the end side. Explanations only inside
 *  the "?", never as a note under the name (user, 16.12.2026). `value`: a value shown under the name (a path). */
function Row({ title, help, value, stacked, children }: { title: string; help?: ReactNode; value?: ReactNode; stacked?: boolean; children: ReactNode }) {
  const id = useId();
  return (
    <div className={`set-row${stacked ? ' is-stacked' : ''}`}>
      <div className="set-text">
        <div className="set-title">
          <LabelIdContext.Provider value={`${id}label`}>
            <HelpLabel text={title} help={help ? { title, body: help } : undefined} />
          </LabelIdContext.Provider>
        </div>
        {value && <div className="set-help">{value}</div>}
      </div>
      <div className="set-control">{linkControl(children, id, `${id}label`)}</div>
    </div>
  );
}

/** Program settings. Every change is saved at once; window settings apply from the next start. */
export default function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { prefs, update, reset, preview } = usePreferences();
  const themeChoice = useThemePreference();
  const [section, setSection] = useState<SectionKey>('look');
  const [info, setInfo] = useState<Info | null>(null);
  const [folderOpen, setFolderOpen] = useState(false);

  useEffect(() => {
    if (!open || info) return;
    fetch('/preferences/info')
      .then((r) => r.json())
      .then(setInfo)
      .catch(() => setInfo(null));
  }, [open, info]);

  const set = async (changes: Partial<Preferences>) => {
    if (!(await update(changes))) showError(`ההגדרה לא נשמרה. ${TRY_AGAIN}`);
  };

  const openFolder = async () => {
    const r = await fetch('/preferences/open-cases-folder', { method: 'POST' }).catch(() => null);
    if (!r?.ok) showError('התיקייה לא נפתחה. יש לבדוק שהיא עדיין קיימת, ושהמחשב מחובר לרשת אם היא משותפת.');
  };

  const confirmReset = () =>
    Modal.confirm({
      title: 'לשחזר את ברירות המחדל?',
      content: 'ההגדרות בקטגוריות מראה, לקוחות, תוצאות, כתב תביעה, עזרה וחלון יחזרו לברירת המחדל. הלקוחות, התיקים, פרטי המשרד והתיקיות לא משתנים.',
      okText: 'שחזר',
      cancelText: 'ביטול',
      onOk: async () => {
        if (await reset()) message.success('שוחזר');
        else showError(`ברירות המחדל לא שוחזרו. ${TRY_AGAIN}`);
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
          <Button icon={<UndoOutlined />} onClick={confirmReset}>שחזר ברירות מחדל</Button>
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
              <Row title="גודל תצוגה" help={<>אפשר לשנות את הגודל גם ב-<Keys combos={[['Ctrl', 'גלגלת העכבר']]} />.</>}>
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
              <Row title="גופן" help="הגופן משתנה בכל מסכי התוכנה. כתב התביעה המופק נשאר בגופן דוד." stacked>
                <FontPicker value={prefs.ui_font} onChange={(f) => set({ ui_font: f })} />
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
              <h3>לקוחות</h3>
              <Row title="מסך פתיחה">
                <Segmented
                  value={prefs.start_screen}
                  onChange={(v) => set({ start_screen: v as Preferences['start_screen'] })}
                  options={[
                    { value: 'home', label: 'מסך הבית' },
                    { value: 'list', label: 'מנהל התיקים' },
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
                title="גילום שכר נטו בלקוח חדש"
                help="כך יגולם שכר נטו בכל לקוח חדש. בכל לקוח אפשר לשנות בשדה גילום לברוטו, בפרטי העובד."
              >
                <Segmented
                  value={prefs.net_to_gross_default}
                  onChange={(v) => set({ net_to_gross_default: v as Preferences['net_to_gross_default'] })}
                  options={[
                    { value: 'brackets', label: 'לפי מדרגות המס' },
                    { value: 'fixed_12', label: '12% קבוע' },
                  ]}
                />
              </Row>
              <Row
                title="עבודה בחגים בלקוח חדש"
                help="החגים שיסומנו בכל לקוח חדש כחגים שהעובד עבד בהם. בלי סימון: לא עבד בחגים. בכל לקוח אפשר לשנות בשדה עבודה בחגים, בהגדרות כלליות. לקוחות קיימים לא משתנים, ובלקוח שנקלט משאלון קובעת התשובה של העובד."
              >
                <Select
                  mode="multiple"
                  aria-label="עבודה בחגים בלקוח חדש"
                  value={prefs.worked_holidays_default}
                  onChange={(v: HolidayId[]) => set({ worked_holidays_default: HOLIDAYS.map((h) => h.id).filter((h) => v.includes(h)) })}
                  options={HOLIDAYS.map((h) => ({ value: h.id, label: h.name }))}
                  placeholder="לא עבד"
                  maxTagCount={0}
                  maxTagPlaceholder={(omitted) => (omitted.length === HOLIDAYS.length ? 'עבד בכל החגים'
                    : omitted.length === 1 ? 'עבד בחג אחד' : `עבד ב-${omitted.length} חגים`)}
                  listHeight={320}
                  showSearch={false}
                  popupRender={(menu) => (
                    <>
                      <div className="set-select-all">
                        <Button size="small" type="text" onClick={() => set({ worked_holidays_default: HOLIDAYS.map((h) => h.id) })}>סמן הכול</Button>
                        <Button size="small" type="text" onClick={() => set({ worked_holidays_default: [] })}>נקה הכול</Button>
                      </div>
                      {menu}
                    </>
                  )}
                  style={{ width: 200 }}
                />
              </Row>
              <Row
                title="תיקיית הלקוחות"
                help="כאן נשמרים כל הלקוחות. כדי ששני מחשבים במשרד יראו את אותם לקוחות, בוחרים בכל אחד מהם בכפתור שנה את אותה תיקייה משותפת ברשת. לקוח שפתוח לעריכה במחשב אחד נפתח במחשב השני לצפייה בלבד."
                value={<span className="set-path" dir="ltr">{info?.cases_dir ?? '…'}</span>}
              >
                <Space>
                  <Button icon={<FolderOpenOutlined />} onClick={openFolder} disabled={!info?.can_open_folder}>
                    פתח תיקייה
                  </Button>
                  <Button onClick={() => setFolderOpen(true)} disabled={!info}>שנה</Button>
                </Space>
              </Row>
              <CasesFolderDialog
                open={folderOpen}
                currentPath={info?.cases_dir ?? ''}
                shared={!!info?.cases_dir_shared}
                onClose={() => setFolderOpen(false)}
                onChanged={() => setInfo(null)}
              />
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
              <Row title="מועד ההתיישנות ללא הקפאה" help="בגרף ההתיישנות, כשיש הקפאה: קו מקווקו במועד שבו הייתה מתחילה התקופה הנתבעת אילו לא היו הקפאות.">
                <Switch checked={prefs.show_base_limitation} onChange={(on) => set({ show_base_limitation: on })} />
              </Row>
              <Row title="גרף התיישנות כשלא חלה התיישנות" help="גרף ההתיישנות והשפעתה על כל זכות, גם כשלא התיישן דבר. כבוי: מוצגת רק הסיבה.">
                <Switch checked={prefs.show_unaffected_limitation} onChange={(on) => set({ show_unaffected_limitation: on })} />
              </Row>
              <Row title="כלים למפתחים" help="הלשונית &quot;קובץ נתונים (למפתחים)&quot; בטופס, וכפתורי הייצוא לקובץ נתונים בסוף דף התוצאות. הם נועדו לבדיקת התוכנה בלבד.">
                <Switch checked={prefs.show_dev_tools} onChange={(on) => set({ show_dev_tools: on })} />
              </Row>
            </>
          )}

          {section === 'claim' && (
            <>
              <h3>כתב תביעה</h3>
              <Row
                title="פיצויים לפי חוק הודעה לעובד"
                help="הסכום שכל לקוח חדש מקבל. אחר כך הסכום שייך ללקוח, ומשנים אותו רק בלקוח עצמו: שינוי כאן לא משנה לקוחות שכבר קיימים. עד 15,000 ₪, תקרת החוק. ככל שהסכום גבוה יותר, סכום התביעה גבוה יותר, וכך גם האגרה שמשלמים בהגשה."
              >
                <AmountInput
                  value={prefs.notice_law_default}
                  defaultAmount={DEFAULT_PREFERENCES.notice_law_default}
                  min={500}
                  max={15000}
                  step={500}
                  onChange={(v) => {
                    const amount = v ?? DEFAULT_PREFERENCES.notice_law_default;
                    if (amount >= 500 && amount <= 15000 && amount % 500 === 0) set({ notice_law_default: amount });
                  }}
                  style={{ width: 150 }}
                />
              </Row>
            </>
          )}

          {section === 'office' && <OfficeSettings Row={Row} />}
          {section === 'network' && <NetworkSettings Row={Row} />}
          {section === 'library' && <LibrarySettings Row={Row} />}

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
              <Row title="מצב חלון בהפעלה" help="השינוי יחול בהפעלה הבאה של התוכנה.">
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

          {section === 'updates' && (
            <>
              <UpdatesSettings version={info?.app_version} Row={Row} />
            </>
          )}
        </div>
      </div>
    </Modal>
  );
}
