/**
 * Case session: open / new / leave the editor, global shortcuts, window title,
 * reopening the open case after a page reload.
 */
import type { CalcError } from './calcErrorRank';
import { useEffect, useRef, useState } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { Button, message, Modal } from 'antd';
import type { AutoSave, ViewMode } from './types';
import type { SSOTInput } from '../types';
import { createEmptyInput, normalizeInput } from './helpers';
import { newClientDefaults } from '../preferences';
import { TRY_AGAIN, showError } from './notify';

const SAVE_FAILED = 'השינויים לא נשמרו, ולכן הלקוח נשאר פתוח. יש לנסות לשמור שוב ב-Ctrl+S.';

const OPEN_CASE_KEY = 'cw.openCase';

type ModalApi = ReturnType<typeof Modal.useModal>[0];

// A text field keeps its own undo/redo (native browser behaviour)
const isTextField = (el: EventTarget | null) => {
  if (!(el instanceof HTMLElement)) return false;
  if (el.isContentEditable || el.tagName === 'TEXTAREA') return true;
  if (el.tagName !== 'INPUT') return false;
  const type = (el as HTMLInputElement).type;
  return !['checkbox', 'radio', 'button', 'submit', 'range', 'color', 'file'].includes(type);
};

export function useCaseSession({
  autoSave,
  formData,
  replaceState,
  undo,
  redo,
  viewMode,
  setViewMode,
  editorTab,
  autosaveOn,
  confirmUnsaved,
  setResult,
  setError,
  modal,
  onCaseLoaded,
}: {
  autoSave: AutoSave;
  formData: SSOTInput;
  replaceState: (s: SSOTInput) => void;
  undo: () => boolean;
  redo: () => boolean;
  viewMode: ViewMode;
  setViewMode: Dispatch<SetStateAction<ViewMode>>;
  editorTab: string;
  autosaveOn: boolean;
  confirmUnsaved: boolean;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
  setError: Dispatch<SetStateAction<CalcError[] | null>>;
  modal: ModalApi;
  /** A case was opened: its saved results are valid (fresh), or it had results that must be recalculated */
  onCaseLoaded: (input: SSOTInput, results: 'fresh' | 'recalculate' | 'none') => void;
}) {
  const { caseId, hasUnsavedChanges, lastSavedAt, save, load, createNewCase, closeCase, markDirty } = autoSave;

  // Undo/redo change the document: autosave treats them as edits
  const handleUndo = () => { if (undo()) markDirty(); };
  const handleRedo = () => { if (redo()) markDirty(); };

  const handleLoadCase = async (loadCaseId: string) => {
    autoSave.cancelPendingSave();
    const res = await load(loadCaseId);
    if (res.success && res.input) {
      // The loaded case is the start of the undo history
      const input = normalizeInput(res.input);
      replaceState(input);
      setResult((res.cache?.ssot as Record<string, unknown> | undefined) ?? null);
      setError(null);
      setViewMode('editor');
      if (res.version_warning) message.warning(res.version_warning);
      // Another computer has the client open (shared folder): it opens for viewing only
      if (res.read_only) modal.info({ title: 'לצפייה בלבד', content: res.read_only_message, okText: 'הבנתי' });
      // Results saved by another version, or before the last change, are recalculated at once
      onCaseLoaded(input, res.cache?.ssot ? 'fresh' : res.version_changed || res.results_outdated ? 'recalculate' : 'none');
      return true;
    }
    showError(res.error || `הלקוח לא נפתח. ${TRY_AGAIN}`);
    return false;
  };

  // A new case is written to disk only after the first change
  const handleNewCase = () => {
    createNewCase();
    replaceState(createEmptyInput(newClientDefaults()));
    setResult(null);
    setError(null);
    setViewMode('editor');
    // Ready to type: the cursor stands in the first field
    window.setTimeout(() => document.querySelector<HTMLElement>('.form-section-case input')?.focus({ preventScroll: true }), 100);
  };

  // A new client inside a matter (תיק): starts with the matter's defendants, industry and
  // district, and joins the matter when first saved
  const handleNewClientInMatter = async (matterId: string) => {
    let shared: Record<string, unknown> = {};
    try {
      const r = await fetch(`/matters/${encodeURIComponent(matterId)}/new-client`);
      if (r.ok) shared = (await r.json()).input ?? {};
    } catch { /* start empty */ }
    const empty = createEmptyInput(newClientDefaults()) as unknown as Record<string, unknown>;
    const claimDoc = { ...(empty.claim_document as object), ...(shared.claim_document as object) };
    createNewCase(Object.keys(shared).length > 0, matterId);
    replaceState(normalizeInput({ ...empty, ...shared, claim_document: claimDoc }));
    setResult(null);
    setError(null);
    setViewMode('editor');
  };

  // Replace the form with other data (JSON tab) as a new, unsaved case
  const loadAsNewCase = (input: SSOTInput) => {
    createNewCase(true);
    replaceState(normalizeInput(input));
    setResult(null);
    setError(null);
  };

  const leave = (target: ViewMode) => {
    closeCase();
    setViewMode(target);
  };

  const handleLeaveEditor = async (target: 'list' | 'home') => {
    if (viewMode !== 'editor') { setViewMode(target); return; }
    if (!hasUnsavedChanges) { leave(target); return; }
    // With autosave on, leaving simply saves
    if (autosaveOn) {
      const r = await save();
      if (r.success) leave(target);
      else showError(SAVE_FAILED);
      return;
    }
    if (!confirmUnsaved) { leave(target); return; }
    const m = modal.confirm({
      title: 'שינויים לא שמורים',
      content: 'לשמור את השינויים בלקוח?',
      okText: 'שמור',
      cancelText: 'ביטול',
      autoFocusButton: 'ok',
      onOk: async () => {
        const r = await save();
        if (r.success) leave(target);
        else showError(SAVE_FAILED);
      },
      footer: (_, { OkBtn, CancelBtn }) => (
        <>
          <CancelBtn />
          <Button danger onClick={() => { m.destroy(); leave(target); }}>אל תשמור</Button>
          <OkBtn />
        </>
      ),
    });
  };

  // Window title (single source): page, case name, unsaved marker
  const caseTitle = formData.case_metadata?.case_name || 'לקוח ללא שם';
  useEffect(() => {
    const page =
      viewMode === 'home' ? null
      : viewMode === 'list' ? 'מנהל התיקים'
      : `${hasUnsavedChanges ? '* ' : ''}${caseTitle}${editorTab === 'json' ? ' · קובץ נתונים' : ''}`;
    document.title = page ? `${page} – אשף התביעות` : 'אשף התביעות';
  }, [viewMode, editorTab, caseTitle, hasUnsavedChanges]);

  // Global shortcuts, editor only. Matched on the physical key so a Hebrew layout works too.
  // Ctrl+S never opens the browser's "Save page as" (outside the editor it does nothing).
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      if (e.code === 'KeyS') {
        e.preventDefault();
        if (viewMode === 'editor' && caseId) void save();
        return;
      }
      if (viewMode !== 'editor') return;
      const isUndo = e.code === 'KeyZ' && !e.shiftKey;
      const isRedo = (e.code === 'KeyZ' && e.shiftKey) || e.code === 'KeyY';
      if (!isUndo && !isRedo) return;
      // Inside a text field the field's own undo applies
      if (isTextField(e.target)) return;
      e.preventDefault();
      if (isUndo) handleUndo(); else handleRedo();
    };
    document.addEventListener('keydown', onKeyDown, true);
    return () => document.removeEventListener('keydown', onKeyDown, true);
  });

  // Reopen the case that was open before a page reload
  const [restoreId] = useState(() => sessionStorage.getItem(OPEN_CASE_KEY));
  // While the case is being reopened the start screen is not shown (no flash of it)
  const [restoring, setRestoring] = useState(() => !!restoreId);
  const restored = useRef(false);
  useEffect(() => {
    if (restored.current || !restoreId) return;
    restored.current = true;
    void handleLoadCase(restoreId)
      .then((ok) => { if (!ok) sessionStorage.removeItem(OPEN_CASE_KEY); })
      .finally(() => setRestoring(false));
  });
  useEffect(() => {
    // Only a case that exists on disk can be reopened
    if (viewMode === 'editor' && caseId && lastSavedAt) sessionStorage.setItem(OPEN_CASE_KEY, caseId);
    else if (viewMode !== 'editor') sessionStorage.removeItem(OPEN_CASE_KEY);
  }, [viewMode, caseId, lastSavedAt]);

  return {
    restoring,
    caseTitle,
    handleUndo,
    handleRedo,
    handleLoadCase,
    handleNewCase,
    handleNewClientInMatter,
    loadAsNewCase,
    handleLeaveEditor,
  };
}
