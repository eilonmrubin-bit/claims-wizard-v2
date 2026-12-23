/**
 * Auto-save hook for case management.
 *
 * Features:
 * - Debounced auto-save (after the last change)
 * - Manual save (Ctrl+S / toolbar)
 * - Unsaved changes indicator, tracked by a revision counter: a save clears it
 *   only when nothing changed while the request was in flight
 * - Saves run one after another, each with the latest form data
 * - beforeunload warning (optional)
 * - Shared network folder: an edit lock while the client is open (renewed every minute), and
 *   "view only" when another computer has it open or saved it meanwhile (nothing is overwritten)
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { Modal } from 'antd';
import type { SSOTInput } from '../types';

export type SaveStatus = 'saved' | 'saving' | 'unsaved' | 'error';

export interface CaseCache {
  input_hash: string;
  computed_at: string;
  /** null: results of an earlier input, not stored again (the case says they are outdated) */
  ssot: Record<string, unknown> | null;
}

interface SaveResult {
  success: boolean;
  saved_at?: string;
  error?: string;
  /** Refused so as not to overwrite another computer's work */
  conflict?: boolean;
}

interface LoadResult {
  success: boolean;
  input?: SSOTInput;
  cache?: CaseCache;
  needs_recalculation: boolean;
  error?: string;
  version_warning?: string;
  last_modified?: string | null;
  version_changed?: boolean;
  /** The case was edited after its last calculation: the saved results were dropped */
  results_outdated?: boolean;
  /** Another computer has the client open: opened for viewing only */
  read_only?: boolean;
  read_only_message?: string | null;
}

// The edit lock is renewed this often while a client is open (it lapses after 3 minutes)
const LOCK_RENEW_MS = 60_000;

const releaseLock = (id: string) => {
  void fetch(`/cases/${encodeURIComponent(id)}/unlock`, { method: 'POST', keepalive: true }).catch(() => undefined);
};

interface SaveOptions {
  /** Fresh calculation results to store with the case */
  cache?: CaseCache;
  /** The input the results were calculated from */
  cacheInput?: SSOTInput;
  /** The page is closing: the request must outlive it (fetch keepalive, body under 64 KB) */
  keepalive?: boolean;
}

// Browsers refuse keepalive requests over 64 KB
const KEEPALIVE_MAX_BYTES = 60_000;

interface UseAutoSaveOptions {
  debounceMs?: number;
  enabled?: boolean;
  /** Ask the browser to warn before closing/reloading with unsaved changes */
  warnOnUnload?: boolean;
}

const generateCaseId = (): string => {
  return crypto.randomUUID ? crypto.randomUUID() :
    `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
};

const sameInput = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b);

// Marks a stored cache as not matching the saved input (the backend fills an empty hash itself)
const STALE_HASH = 'stale';

/** The marker kept in place of results that no longer match the input: with it, the client is
 *  recalculated when it is next opened. A client that ever had results must never lose it. */
export const staleCache = (computed_at: string): CaseCache => ({ input_hash: STALE_HASH, computed_at, ssot: null });

/** What is stored with a client just opened: its valid results, or the marker when the program
 *  dropped them (another version, or edited since). Null: it was never calculated. */
export const cacheOfLoaded = (r: Pick<LoadResult, 'cache' | 'version_changed' | 'results_outdated' | 'last_modified'>): CaseCache | null =>
  r.cache ?? (r.version_changed || r.results_outdated ? staleCache(r.last_modified || new Date().toISOString()) : null);

export function useAutoSave(
  formData: SSOTInput,
  options: UseAutoSaveOptions = {}
) {
  const { debounceMs = 3000, enabled = true, warnOnUnload = true } = options;

  const [caseId, setCaseIdState] = useState<string | null>(null);
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('saved');
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(null);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);

  const caseIdRef = useRef<string | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const formDataRef = useRef<SSOTInput>(formData);
  // revisionRef: bumped on every change; formRevRef: revision of formDataRef; savedRevRef: revision on disk
  const revisionRef = useRef(0);
  const formRevRef = useRef(0);
  const savedRevRef = useRef(0);
  // Results stored with the case. forInput: the input fresh results were calculated from (null = loaded from disk)
  const cacheRef = useRef<{ cache: CaseCache; forInput: SSOTInput | null } | null>(null);
  const saveChainRef = useRef<Promise<unknown>>(Promise.resolve());
  // A new client created inside a matter (תיק): joins it on its first save
  const pendingMatterRef = useRef<string | null>(null);
  const flushedRevRef = useRef(-1);
  // Last save time of the file as this window knows it: another computer's later save is never overwritten
  const baseModifiedRef = useRef<string | null>(null);
  // Set: the client is open for viewing only (another computer has it open or saved it meanwhile)
  const [readOnlyMessage, setReadOnlyState] = useState<string | null>(null);
  const readOnlyRef = useRef<string | null>(null);
  const setReadOnly = useCallback((msg: string | null) => {
    readOnlyRef.current = msg;
    setReadOnlyState(msg);
  }, []);

  // Keep formDataRef (and its revision) updated
  useEffect(() => {
    formDataRef.current = formData;
    formRevRef.current = revisionRef.current;
  }, [formData]);

  const setCaseId = useCallback((id: string | null) => {
    caseIdRef.current = id;
    setCaseIdState(id);
  }, []);

  const cancelPendingSave = useCallback(() => {
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
  }, []);

  // Start from a clean state: what is in the form now counts as saved
  const resetTracking = useCallback(() => {
    cancelPendingSave();
    savedRevRef.current = revisionRef.current;
    setHasUnsavedChanges(false);
    setSaveStatus('saved');
  }, [cancelPendingSave]);

  const doSave = useCallback(async (opts?: SaveOptions): Promise<SaveResult> => {
    const id = caseIdRef.current;
    if (!id) {
      return { success: false, error: 'No case ID set' };
    }
    // View only: nothing is saved (the status bar says so); leaving the client is not blocked
    if (readOnlyRef.current) return { success: true };
    const input = formDataRef.current;
    const rev = formRevRef.current;

    if (opts?.cache) {
      cacheRef.current = { cache: opts.cache, forInput: opts.cacheInput ?? input };
    }
    let cache: CaseCache | null = null;
    if (cacheRef.current) {
      const { cache: c, forInput } = cacheRef.current;
      cache = forInput === null || sameInput(forInput, input)
        ? c
        // Results of an earlier input: only the marker is sent, not the (large) results
        : staleCache(c.computed_at);
    }

    setSaveStatus('saving');
    try {
      const matter_id = pendingMatterRef.current ?? undefined;
      const base_modified = baseModifiedRef.current;
      let body = JSON.stringify({ case_id: id, input, cache, matter_id, base_modified });
      // Closing: stored results that don't fit a keepalive request are left out, and the marker
      // stays in their place (they are recalculated when the client is next opened)
      if (opts?.keepalive && body.length > KEEPALIVE_MAX_BYTES) {
        body = JSON.stringify({ case_id: id, input, cache: cache && staleCache(cache.computed_at), matter_id, base_modified });
      }
      const response = await fetch('/cases/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body,
        keepalive: !!opts?.keepalive && body.length <= KEEPALIVE_MAX_BYTES,
      });
      const result = await response.json();
      // The user moved to another case meanwhile: leave its state alone
      if (caseIdRef.current !== id) {
        return result.success ? { success: true, saved_at: result.saved_at } : { success: false, error: result.error };
      }
      if (result.success) {
        if (matter_id && pendingMatterRef.current === matter_id) pendingMatterRef.current = null;
        baseModifiedRef.current = result.saved_at;
        setLastSavedAt(result.saved_at);
        if (rev > savedRevRef.current) savedRevRef.current = rev;
        if (revisionRef.current === savedRevRef.current) {
          setHasUnsavedChanges(false);
          setSaveStatus('saved');
        } else {
          // Changed while saving: still unsaved, the debounce will save again
          setSaveStatus('unsaved');
        }
        return { success: true, saved_at: result.saved_at };
      }
      if (result.conflict) {
        // Another computer has the client open, or saved it meanwhile: view only from now on
        setReadOnly(result.error);
        setSaveStatus('saved');
        Modal.warning({ title: 'השינויים לא נשמרו', content: result.error, okText: 'הבנתי' });
        return { success: true };
      }
      setSaveStatus('error');
      return { success: false, error: result.error };
    } catch (err) {
      if (caseIdRef.current === id) setSaveStatus('error');
      return { success: false, error: String(err) };
    }
  }, [setReadOnly]);

  // Save the current form (saves are queued, never run in parallel)
  const save = useCallback((opts?: SaveOptions): Promise<SaveResult> => {
    const next = saveChainRef.current.then(() => doSave(opts));
    saveChainRef.current = next.catch(() => undefined);
    return next;
  }, [doSave]);

  // Load a case; the caller puts result.input into the form
  const load = useCallback(async (loadCaseId: string): Promise<LoadResult> => {
    try {
      const response = await fetch('/cases/load', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: loadCaseId }),
      });
      const result = await response.json();
      if (result.success) {
        const previous = caseIdRef.current;
        if (previous && previous !== loadCaseId) releaseLock(previous);
        setCaseId(loadCaseId);
        pendingMatterRef.current = null;
        resetTracking();
        baseModifiedRef.current = result.last_modified || null;
        setReadOnly(result.read_only ? result.read_only_message || 'הלקוח פתוח במחשב אחר.' : null);
        setLastSavedAt(result.last_modified || null);
        const cache = cacheOfLoaded(result);
        cacheRef.current = cache ? { cache, forInput: null } : null;
      }
      return result;
    } catch (err) {
      return { success: false, needs_recalculation: true, error: String(err) };
    }
  }, [resetTracking, setCaseId, setReadOnly]);

  // Create new case. It is not written to disk until the first change (or dirty=true)
  const createNewCase = useCallback((dirty = false, matterId: string | null = null): string => {
    const newId = generateCaseId();
    if (caseIdRef.current) releaseLock(caseIdRef.current);
    baseModifiedRef.current = null;
    setReadOnly(null);
    pendingMatterRef.current = matterId;
    setCaseId(newId);
    resetTracking();
    setLastSavedAt(null);
    cacheRef.current = null;
    if (dirty) {
      revisionRef.current += 1;
      setHasUnsavedChanges(true);
      setSaveStatus('unsaved');
    }
    return newId;
  }, [resetTracking, setCaseId, setReadOnly]);

  // Leave the editor: nothing is saved any more until a case is opened
  const closeCase = useCallback(() => {
    if (caseIdRef.current && !readOnlyRef.current) releaseLock(caseIdRef.current);
    resetTracking();
    setCaseId(null);
    setReadOnly(null);
    cacheRef.current = null;
  }, [resetTracking, setCaseId, setReadOnly]);

  // While a saved client is open for editing, renew its edit lock (another computer then opens it view only).
  // Closing the window releases it; a computer switched off loses it after 3 minutes.
  useEffect(() => {
    if (!caseId || !lastSavedAt || readOnlyMessage) return;
    const renew = async () => {
      try {
        const r = await fetch(`/cases/${encodeURIComponent(caseId)}/lock`, { method: 'POST' });
        const state = r.ok ? await r.json() : null;
        if (state?.read_only && caseIdRef.current === caseId) {
          setReadOnly(state.message);
          Modal.warning({ title: 'הלקוח נפתח במחשב אחר', content: state.message, okText: 'הבנתי' });
        }
      } catch { /* the save check still guards */ }
    };
    void renew();
    const timer = window.setInterval(renew, LOCK_RENEW_MS);
    const onHide = () => releaseLock(caseId);
    window.addEventListener('pagehide', onHide);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('pagehide', onHide);
    };
    // lastSavedAt: only whether the client is on disk yet matters, not each save
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseId, !!lastSavedAt, readOnlyMessage, setReadOnly]);

  // Mark as dirty (called on every form change)
  const [revision, setRevision] = useState(0);
  const markDirty = useCallback(() => {
    revisionRef.current += 1;
    setRevision(revisionRef.current);
    setHasUnsavedChanges(true);
    setSaveStatus((s) => (s === 'saving' ? s : 'unsaved'));
  }, []);

  // Discard: treat the form as saved
  const markClean = resetTracking;

  // Auto-save effect with debouncing
  useEffect(() => {
    if (!enabled || !caseId || !hasUnsavedChanges) {
      return;
    }
    cancelPendingSave();
    debounceRef.current = setTimeout(() => {
      debounceRef.current = null;
      void save();
    }, debounceMs);
    return cancelPendingSave;
  }, [enabled, caseId, hasUnsavedChanges, debounceMs, save, revision, cancelPendingSave]);

  // Closing / reloading / hiding the window with autosave on: save now instead of waiting for the delay
  useEffect(() => {
    if (!enabled || !caseId) return;
    const flush = () => {
      if (readOnlyRef.current) return;
      const rev = revisionRef.current;
      if (rev === savedRevRef.current || rev === flushedRevRef.current) return;
      flushedRevRef.current = rev;
      cancelPendingSave();
      // Not queued behind a save in flight: the request has to start before the page goes
      void doSave({ keepalive: true });
    };
    const onVisibility = () => { if (document.visibilityState === 'hidden') flush(); };
    window.addEventListener('pagehide', flush);
    window.addEventListener('beforeunload', flush);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      window.removeEventListener('pagehide', flush);
      window.removeEventListener('beforeunload', flush);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [enabled, caseId, doSave, cancelPendingSave]);

  // beforeunload warning (with autosave on, the changes are saved on the way out instead)
  useEffect(() => {
    if (!warnOnUnload || !hasUnsavedChanges || enabled) return;
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
      return '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [hasUnsavedChanges, warnOnUnload, enabled]);

  return {
    caseId,
    saveStatus,
    readOnlyMessage,
    lastSavedAt,
    hasUnsavedChanges,
    save,
    load,
    createNewCase,
    closeCase,
    markDirty,
    markClean,
    cancelPendingSave,
  };
}
