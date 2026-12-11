import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { PreferencesContext, UI_SCALE_STEP, cache, cachedPreferences, clampScale, themeStore, useEffectiveTheme } from '../preferences';
import type { Preferences } from '../preferences';
import { fontStack } from '../fonts';

/** Same values apart from the theme (the theme lives in themeStore) */
const sameExceptTheme = (a: Preferences, b: Preferences) =>
  Object.keys({ ...a, ...b }).every((k) => k === 'theme' || a[k as keyof Preferences] === b[k as keyof Preferences]);

/** Light/dark on <html>: every colour is a CSS variable keyed on data-theme */
function ThemeSync() {
  const mode = useEffectiveTheme();
  useLayoutEffect(() => {
    document.documentElement.setAttribute('data-theme', mode);
    // Window frame colour (Edge/Chrome app window) follows the app's title bar
    document.querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', mode === 'dark' ? '#0F1113' : '#2F3437');
  }, [mode]);
  return null;
}

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Preferences>(cachedPreferences);
  const [loaded, setLoaded] = useState(false);
  const current = useRef<Preferences>(prefs);

  // Show new preferences. A theme-only change doesn't touch React state, so nothing renders again.
  const apply = useCallback((next: Preferences) => {
    const prev = current.current;
    current.current = next;
    cache(next);
    themeStore.set(next.theme);
    if (!sameExceptTheme(prev, next)) setPrefs(next);
  }, []);

  useEffect(() => {
    fetch('/preferences')
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((p: Preferences) => apply(p))
      .catch(() => {
        // keep the cached copy
      })
      .finally(() => setLoaded(true));
  }, [apply]);

  // Size and motion apply to the whole page — before paint, so nothing animates and then snaps
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.style.setProperty('zoom', prefs.ui_scale === 100 ? '' : String(prefs.ui_scale / 100));
    // vh inside a zoomed page is scaled by the zoom: --ui-zoom lets CSS size things to the window
    root.style.setProperty('--ui-zoom', String(prefs.ui_scale / 100));
    root.classList.toggle('motion-off', prefs.motion === 'off');
  }, [prefs.ui_scale, prefs.motion]);

  // Font of the whole program: index.css reads both variables everywhere
  useLayoutEffect(() => {
    const root = document.documentElement;
    const stack = fontStack(prefs.ui_font);
    root.style.setProperty('--ui-font', stack);
    root.style.setProperty('--doc-font', stack);
  }, [prefs.ui_font]);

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
    const before = current.current;
    apply({ ...before, ...changes });
    try {
      const r = await fetch('/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(changes),
      });
      if (!r.ok) throw new Error();
      const saved: Preferences = await r.json();
      apply(saved);
      return true;
    } catch {
      apply(before);
      return false;
    }
  }, [apply]);

  const reset = useCallback(async () => {
    try {
      const r = await fetch('/preferences/reset', { method: 'POST' });
      if (!r.ok) throw new Error();
      const saved: Preferences = await r.json();
      apply(saved);
      return true;
    } catch {
      return false;
    }
  }, [apply]);

  const preview = useCallback((changes: Partial<Preferences>) => apply({ ...current.current, ...changes }), [apply]);

  // Ctrl + mouse wheel changes the page size setting itself (not the browser zoom), so the
  // slider in Settings always shows the real size. Saved once the wheel stops.
  useEffect(() => {
    let timer = 0;
    const onWheel = (e: WheelEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.deltaY === 0) return;
      e.preventDefault();
      const now = current.current.ui_scale;
      const next = clampScale(now + (e.deltaY < 0 ? UI_SCALE_STEP : -UI_SCALE_STEP));
      if (next === now) return;
      preview({ ui_scale: next });
      window.clearTimeout(timer);
      timer = window.setTimeout(() => { void update({ ui_scale: current.current.ui_scale }); }, 500);
    };
    window.addEventListener('wheel', onWheel, { passive: false });
    return () => {
      window.removeEventListener('wheel', onWheel);
      window.clearTimeout(timer);
    };
  }, [preview, update]);

  return (
    <PreferencesContext.Provider value={{ prefs, loaded, update, reset, preview }}>
      <ThemeSync />
      {children}
    </PreferencesContext.Provider>
  );
}

