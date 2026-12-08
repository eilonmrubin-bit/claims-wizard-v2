import { useCallback, useEffect, useLayoutEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { DEFAULT_PREFERENCES, PreferencesContext, cache, cachedPreferences } from '../preferences';
import type { Preferences } from '../preferences';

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

  // Size and motion apply to the whole page — before paint, so nothing animates and then snaps
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.style.setProperty('zoom', prefs.ui_scale === 100 ? '' : String(prefs.ui_scale / 100));
    root.classList.toggle('motion-off', prefs.motion === 'off');
  }, [prefs.ui_scale, prefs.motion]);

  // Light/dark switch: turn transitions off for the frame in which the colours
  // change. The observer runs before the browser restyles, whatever changed the theme
  // (toolbar, settings, or the system theme).
  useEffect(() => {
    const root = document.documentElement;
    let frame = 0;
    const observer = new MutationObserver(() => {
      root.classList.add('theme-switching');
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => root.classList.remove('theme-switching'));
      });
    });
    observer.observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      root.classList.remove('theme-switching');
    };
  }, []);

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

  return <PreferencesContext.Provider value={{ prefs, loaded, update, reset }}>{children}</PreferencesContext.Provider>;
}

