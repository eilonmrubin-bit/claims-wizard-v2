/**
 * Program preferences (look, behaviour, window), saved by the backend in preferences.json.
 * A copy is kept in localStorage so the first paint already has the right theme and size.
 */
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';

export interface Preferences {
  theme: 'light' | 'dark' | 'system';
  ui_scale: 90 | 100 | 110 | 125 | 150;
  motion: 'on' | 'off';
  start_screen: 'home' | 'list';
  help_mode: 'hover' | 'click';
  autosave: boolean;
  autosave_delay: 3 | 10 | 30;
  confirm_unsaved: boolean;
  window_mode: 'maximized' | 'fullscreen' | 'window';
}

export const DEFAULT_PREFERENCES: Preferences = {
  theme: 'light',
  ui_scale: 100,
  motion: 'on',
  start_screen: 'home',
  help_mode: 'hover',
  autosave: true,
  autosave_delay: 3,
  confirm_unsaved: true,
  window_mode: 'maximized',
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

function cache(p: Preferences) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(p));
  } catch {
    // ignore storage errors
  }
}

interface PreferencesApi {
  prefs: Preferences;
  /** True once the saved preferences were read from the program. */
  loaded: boolean;
  update: (changes: Partial<Preferences>) => Promise<boolean>;
  reset: () => Promise<boolean>;
}

const Ctx = createContext<PreferencesApi>({
  prefs: DEFAULT_PREFERENCES,
  loaded: false,
  update: async () => false,
  reset: async () => false,
});

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Preferences>(cachedPreferences);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    fetch('/preferences')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((p: Preferences) => {
        setPrefs(p);
        cache(p);
      })
      .catch(() => {
        // keep the cached copy
      })
      .finally(() => setLoaded(true));
  }, []);

  // Size and motion apply to the whole page
  useEffect(() => {
    const root = document.documentElement;
    root.style.setProperty('zoom', prefs.ui_scale === 100 ? '' : String(prefs.ui_scale / 100));
    root.classList.toggle('motion-off', prefs.motion === 'off');
  }, [prefs.ui_scale, prefs.motion]);

  const update = useCallback(async (changes: Partial<Preferences>) => {
    let before: Preferences = DEFAULT_PREFERENCES;
    setPrefs((p) => {
      before = p;
      const next = { ...p, ...changes };
      cache(next);
      return next;
    });
    try {
      const r = await fetch('/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(changes),
      });
      if (!r.ok) throw new Error();
      const saved: Preferences = await r.json();
      setPrefs(saved);
      cache(saved);
      return true;
    } catch {
      setPrefs(before);
      cache(before);
      return false;
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const r = await fetch('/preferences/reset', { method: 'POST' });
      if (!r.ok) throw new Error();
      const saved: Preferences = await r.json();
      setPrefs(saved);
      cache(saved);
      return true;
    } catch {
      return false;
    }
  }, []);

  return <Ctx.Provider value={{ prefs, loaded, update, reset }}>{children}</Ctx.Provider>;
}

export const usePreferences = () => useContext(Ctx);

/** The theme actually shown: "system" follows the Windows light/dark setting. */
export function useEffectiveTheme(theme: Preferences['theme']): 'light' | 'dark' {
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
