import { useLayoutEffect } from 'react';
import type { RefObject } from 'react';

/** Steps of narrowing the toolbar (data-fit): 0 = all names, 1 = no names on save/undo/redo,
 *  2 = nor on the buttons at the far end, 3 = icons only (the calculate button keeps its name) */
const STEPS = 3;

/**
 * Narrows the toolbar until it fits, by measuring it: right for any window width, display size and
 * font, which a media query (it ignores the display size) can't be. The names stay for screen readers.
 */
export function useToolbarFit(ref: RefObject<HTMLElement | null>) {
  // After every render too: other buttons may show
  useLayoutEffect(() => {
    const bar = ref.current;
    if (!bar) return;
    let width = -1;
    const fit = () => {
      width = bar.clientWidth;
      for (let step = 0; step <= STEPS; step++) {
        bar.dataset.fit = String(step);
        if (bar.scrollWidth <= bar.clientWidth) break;
      }
    };
    fit();
    const ro = new ResizeObserver(() => { if (bar.clientWidth !== width) fit(); });
    ro.observe(bar);
    // Display size and font are inline styles on <html>
    const mo = new MutationObserver(fit);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['style'] });
    void document.fonts?.ready.then(fit);
    return () => { ro.disconnect(); mo.disconnect(); };
  });
}
