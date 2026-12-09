import { useCallback, useRef } from 'react';

/** Ignore repeat calls within `ms` (double-click on "הוסף" adds one item) */
export function useClickGuard<A extends unknown[]>(fn: (...args: A) => void, ms = 600) {
  const last = useRef(0);
  return useCallback((...args: A) => {
    const now = Date.now();
    if (now - last.current < ms) return;
    last.current = now;
    fn(...args);
  }, [fn, ms]);
}
