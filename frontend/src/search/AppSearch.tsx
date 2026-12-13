/**
 * In-app search: Ctrl+F (any keyboard layout) or the "חיפוש" toolbar button opens it.
 * Finds form steps and fields, results sections, guide topics and terms, also by similar words.
 */
import { useCallback, useEffect, useState } from 'react';
import SearchDialog from './SearchDialog';
import type { SearchNav } from './navigate';
import type { SearchGroup } from './types';
import { onSearchRequest } from './openSearch';


export interface AppSearchProps extends SearchNav {
  /** The screen in view: its results are listed first. */
  screen: SearchGroup;
}

export default function AppSearch(props: AppSearchProps) {
  const [open, setOpen] = useState(false);
  // Each opening reads the screen again (fields that appeared since)
  const [opened, setOpened] = useState(0);
  const [initial, setInitial] = useState('');

  const show = useCallback(() => {
    // Text selected on the page is searched for, as in a browser
    const sel = window.getSelection()?.toString().trim() ?? '';
    setInitial(sel && sel.length <= 40 && !sel.includes('\n') ? sel : '');
    setOpened((n) => n + 1);
    setOpen(true);
  }, []);

  useEffect(() => {
    const off = onSearchRequest(show);
    const onKey = (e: KeyboardEvent) => {
      // e.code: the physical F key, also with a Hebrew layout (כ)
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.code === 'KeyF') {
        e.preventDefault();
        e.stopPropagation();
        show();
      }
    };
    window.addEventListener('keydown', onKey, true);
    return () => {
      window.removeEventListener('keydown', onKey, true);
      off();
    };
  }, [show]);

  if (!open) return null;
  return <SearchDialog key={opened} initial={initial} nav={props} screen={props.screen} onClose={() => setOpen(false)} />;
}
