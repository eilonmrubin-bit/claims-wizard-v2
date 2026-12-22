/**
 * F1 inside a field opens the explanation of that field (its "?"), and of its section when the
 * field has none. The focus stays in the field; Esc closes the explanation. Elsewhere: the guide.
 */
import { useEffect } from 'react';

const SCOPES = '.ant-form-item, .rights-toggle, .set-row, .ant-space, .form-section, .ant-modal';

/** The nearest "?" that belongs to the element, going out from the field to its section. */
export function helpTipFor(el: Element | null): HTMLElement | null {
  for (let scope = el?.closest(SCOPES); scope; scope = scope.parentElement?.closest(SCOPES)) {
    const tip = scope.querySelector<HTMLElement>('.help-tip');
    if (tip) return tip;
  }
  return null;
}

export function useFieldHelpKey(openGuide: () => void) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'F1' || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey) return;
      // Also stops the browser's own help page
      e.preventDefault();
      const tip = helpTipFor(document.activeElement);
      if (tip) tip.click(); else openGuide();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [openGuide]);
}
