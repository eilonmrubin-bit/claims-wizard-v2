/** Global keyboard shortcuts - prevent browser defaults. */
import { useEffect } from 'react';
import type { SSOTInput } from '../types';
import type { AutoSave } from './types';

export function useGlobalShortcuts({ caseId, formData, save, undo, redo }: {
  caseId: string | null;
  formData: SSOTInput;
  save: AutoSave['save'];
  undo: () => void;
  redo: () => void;
}) {
  useEffect(() => {
    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      // Ctrl+S - Save
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        e.stopPropagation();
        if (caseId) {
          save(formData);
        }
        return false;
      }
      // Ctrl+Z - Undo
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        e.stopPropagation();
        undo();
        return false;
      }
      // Ctrl+Shift+Z or Ctrl+Y - Redo
      if ((e.ctrlKey || e.metaKey) && ((e.shiftKey && e.key.toLowerCase() === 'z') || e.key.toLowerCase() === 'y')) {
        e.preventDefault();
        e.stopPropagation();
        redo();
        return false;
      }
    };

    // Use capture phase to intercept before browser
    document.addEventListener('keydown', handleGlobalKeyDown, true);
    return () => document.removeEventListener('keydown', handleGlobalKeyDown, true);
  }, [caseId, formData, save, undo, redo]);
}
