import { useLayoutEffect, useState } from 'react';

const focusable = (el: Element | null): el is HTMLElement => el instanceof HTMLElement && el !== document.body;

/**
 * While `open` is on, remembers what had the focus before; when it turns off (or the component goes
 * away) the focus returns there, unless it already moved to another place on the page.
 */
export function useReturnFocus(open: boolean, fallback?: string) {
  // Read while rendering: by the time effects run, a field of the layer may already have the focus
  const [layer, setLayer] = useState(() => ({ open, before: open ? document.activeElement : null }));
  if (layer.open !== open) setLayer({ open, before: open ? document.activeElement : layer.before });
  const { before } = layer;
  useLayoutEffect(() => {
    if (!open) return;
    return () => {
      window.setTimeout(() => {
        const now = document.activeElement;
        if (now && now !== document.body && now.isConnected && !now.closest('.ant-modal, .ant-modal-wrap')) return;
        const target = focusable(before) && before.isConnected ? before
          : fallback ? document.querySelector<HTMLElement>(fallback) : null;
        target?.focus({ preventScroll: true });
      }, 0);
    };
  }, [open, before, fallback]);
}
