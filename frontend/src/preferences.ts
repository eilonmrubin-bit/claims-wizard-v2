/**
 * Program preferences (look, behaviour, window), saved by the backend in preferences.json.
 * A copy is kept in localStorage so the first paint already has the right theme and size.
 */
import { createContext, useContext, useEffect, useState, useSyncExternalStore } from 'react';
import { DEFAULT_FONT } from './fonts';
import type { UiFont } from './fonts';
import type { HolidayId } from './types';

export interface Preferences {
  theme: 'light' | 'dark' | 'system';
  /** Page size in percent: 80–150 in steps of 5 */
  ui_scale: number;
  motion: 'on' | 'off';
  /** Font of the program's screens (not of the exported claim) */
  ui_font: UiFont;
  start_screen: 'home' | 'list';
  help_mode: 'hover' | 'click';
  autosave: boolean;
  autosave_delay: 3 | 10 | 30;
  confirm_unsaved: boolean;
  window_mode: 'maximized' | 'fullscreen' | 'window';
  /** Results: subtotals in the claim summary even when limitation and deductions cut nothing */
  show_all_totals: boolean;
  /** Results: table columns that are empty or only repeat another column */
  show_empty_columns: boolean;
  /** Results: the limitation date without freezes (limitation timeline) */
  show_base_limitation: boolean;
  /** Results: the limitation card even when limitation cuts nothing */
  show_unaffected_limitation: boolean;
  /** The developer tools: the JSON tab in the form and the JSON export buttons in the results */
  show_dev_tools: boolean;
  /** Statement of claim: amount claimed under the employee-notice law when none is typed (500–15,000 ₪) */
  notice_law_default: number;
  /** New clients: how a net wage is grossed up (each client can change it in the form) */
  net_to_gross_default: 'brackets' | 'fixed_12';
  /** New clients: the holidays the worker worked on (each client can change them in the form) */
  worked_holidays_default: HolidayId[];
}

export const DEFAULT_PREFERENCES: Preferences = {
  theme: 'light',
  ui_scale: 100,
  motion: 'on',
  ui_font: DEFAULT_FONT,
  start_screen: 'home',
  help_mode: 'hover',
  autosave: true,
  autosave_delay: 3,
  confirm_unsaved: true,
  window_mode: 'maximized',
  show_all_totals: false,
  show_empty_columns: false,
  show_base_limitation: false,
  show_unaffected_limitation: false,
  show_dev_tools: false,
  notice_law_default: 15000,
  net_to_gross_default: 'brackets',
  worked_holidays_default: [],
};

const CACHE_KEY = 'claims-wizard-preferences';
const LEGACY_THEME_KEY = 'claims-wizard-color-mode';

/** Read the cached copy synchronously (falls back to the old theme key, then defaults). */
export function cachedPreferences(): Preferences {
  try {
    const raw = localStorage.getItem(CACHE_KEY);
    if (raw) return { ...DEFAULT_PREFERENCES, ...JSON.parse(raw) };
    const legacy = localStorage.getItem(LEGACY_THEME_KEY);
    if (legacy === 'light' || legacy === 'dark') return { ...DEFAULT_PREFERENCES, theme: legacy };
  } catch {
    // ignore storage errors
  }
  return DEFAULT_PREFERENCES;
}

/** What a new client starts with (helpers.createEmptyInput): written into the client, then its own. */
export function newClientDefaults(): { netToGross: Preferences['net_to_gross_default']; noticeLaw: number; workedHolidays: HolidayId[] } {
  const p = cachedPreferences();
  return { netToGross: p.net_to_gross_default, noticeLaw: p.notice_law_default, workedHolidays: p.worked_holidays_default };
}

export function cache(p: Preferences) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(p));
  } catch {
    // ignore storage errors
  }
}

export interface PreferencesApi {
  prefs: Preferences;
  /** True once the saved preferences were read from the program. */
  loaded: boolean;
  update: (changes: Partial<Preferences>) => Promise<boolean>;
  reset: () => Promise<boolean>;
  /** Show a change at once without saving it (slider drag); save with update() */
  preview: (changes: Partial<Preferences>) => void;
}

export const PreferencesContext = createContext<PreferencesApi>({
  prefs: DEFAULT_PREFERENCES,
  loaded: false,
  update: async () => false,
  reset: async () => false,
  preview: () => {},
});

export const usePreferences = () => useContext(PreferencesContext);

export const UI_SCALE_MIN = 80;
export const UI_SCALE_MAX = 150;
export const UI_SCALE_STEP = 5;
export const clampScale = (n: number) =>
  Math.min(UI_SCALE_MAX, Math.max(UI_SCALE_MIN, Math.round(n / UI_SCALE_STEP) * UI_SCALE_STEP));

// The theme choice lives outside the preferences state: switching it only changes the page's
// data-theme attribute (all colours are CSS variables), so the app doesn't render again.
// prefs.theme in PreferencesContext may lag behind; read the theme with useThemePreference().
let themeChoice: Preferences['theme'] = cachedPreferences().theme;
const themeListeners = new Set<() => void>();
export const themeStore = {
  get: () => themeChoice,
  set: (t: Preferences['theme']) => {
    if (t === themeChoice) return;
    themeChoice = t;
    themeListeners.forEach((l) => l());
  },
  subscribe: (l: () => void) => {
    themeListeners.add(l);
    return () => { themeListeners.delete(l); };
  },
};

/** The chosen theme (light / dark / system) */
export const useThemePreference = () => useSyncExternalStore(themeStore.subscribe, themeStore.get);

/** The theme actually shown: "system" follows the Windows light/dark setting. */
export function useEffectiveTheme(): 'light' | 'dark' {
  const theme = useThemePreference();
  const query = '(prefers-color-scheme: dark)';
  const [systemDark, setSystemDark] = useState(() => window.matchMedia?.(query).matches ?? false);
  useEffect(() => {
    const mq = window.matchMedia?.(query);
    if (!mq) return;
    const on = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener('change', on);
    return () => mq.removeEventListener('change', on);
  }, []);
  if (theme === 'system') return systemDark ? 'dark' : 'light';
  return theme;
}
