/**
 * useUndoRedo - Undo/Redo hook for form state management.
 *
 * Features:
 * - Debounced history entries (500ms): a burst of edits is one undo step
 * - Maximum 50 entries in history
 * - Session-only (not persisted)
 * - replaceState(): load a new document (opened case, new case) as the
 *   history base, so undo can never go back past it
 *
 * Keyboard shortcuts are handled in App.tsx.
 */

import { useState, useEffect, useCallback, useRef } from 'react';

interface UseUndoRedoOptions {
  maxHistory?: number;
  debounceMs?: number;
}

interface UseUndoRedoReturn<T> {
  state: T;
  setState: (newState: T | ((prev: T) => T)) => void;
  /** Returns true when a step was undone */
  undo: () => boolean;
  /** Returns true when a step was redone */
  redo: () => boolean;
  canUndo: boolean;
  canRedo: boolean;
  /** Replace the state and start a fresh history from it (not undoable) */
  replaceState: (newState: T) => void;
}

const same = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b);

export function useUndoRedo<T>(
  initialState: T,
  options: UseUndoRedoOptions = {}
): UseUndoRedoReturn<T> {
  const { maxHistory = 50, debounceMs = 500 } = options;

  const [state, setStateInternal] = useState<T>(initialState);
  // History lives in refs (read synchronously by undo/redo); the counters only trigger re-renders
  const [stackSizes, setStackSizes] = useState({ undo: 0, redo: 0 });
  // An edit burst is waiting for its debounce (it can already be undone)
  const [burstPending, setBurstPending] = useState(false);

  const stateRef = useRef<T>(initialState);
  const undoStackRef = useRef<T[]>([]);
  const redoStackRef = useRef<T[]>([]);
  // State at the last history boundary, and the base of the edit burst in progress
  const committedRef = useRef<T>(initialState);
  const burstPendingRef = useRef(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const syncSizes = useCallback(() => {
    setStackSizes({ undo: undoStackRef.current.length, redo: redoStackRef.current.length });
  }, []);

  const clearTimer = () => {
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
  };

  // Close the edit burst in progress: record its starting state as one undo step
  const flush = useCallback(() => {
    clearTimer();
    if (!burstPendingRef.current) return;
    burstPendingRef.current = false;
    setBurstPending(false);
    const base = committedRef.current;
    const current = stateRef.current;
    if (same(base, current)) return;
    undoStackRef.current = [...undoStackRef.current, base].slice(-maxHistory);
    redoStackRef.current = [];
    committedRef.current = current;
    syncSizes();
  }, [maxHistory, syncSizes]);

  const setState = useCallback((newStateOrUpdater: T | ((prev: T) => T)) => {
    const prev = stateRef.current;
    const next = typeof newStateOrUpdater === 'function'
      ? (newStateOrUpdater as (p: T) => T)(prev)
      : newStateOrUpdater;
    stateRef.current = next;
    setStateInternal(next);
    burstPendingRef.current = true;
    setBurstPending(true);
    clearTimer();
    debounceRef.current = setTimeout(flush, debounceMs);
  }, [debounceMs, flush]);

  const undo = useCallback(() => {
    // An edit burst still waiting for its debounce is its own step
    flush();
    const stack = undoStackRef.current;
    if (stack.length === 0) return false;
    const prevState = stack[stack.length - 1];
    undoStackRef.current = stack.slice(0, -1);
    redoStackRef.current = [...redoStackRef.current, stateRef.current];
    stateRef.current = prevState;
    committedRef.current = prevState;
    setStateInternal(prevState);
    syncSizes();
    return true;
  }, [flush, syncSizes]);

  const redo = useCallback(() => {
    flush();
    const stack = redoStackRef.current;
    if (stack.length === 0) return false;
    const nextState = stack[stack.length - 1];
    redoStackRef.current = stack.slice(0, -1);
    undoStackRef.current = [...undoStackRef.current, stateRef.current].slice(-maxHistory);
    stateRef.current = nextState;
    committedRef.current = nextState;
    setStateInternal(nextState);
    syncSizes();
    return true;
  }, [flush, maxHistory, syncSizes]);

  const replaceState = useCallback((newState: T) => {
    clearTimer();
    burstPendingRef.current = false;
    setBurstPending(false);
    undoStackRef.current = [];
    redoStackRef.current = [];
    stateRef.current = newState;
    committedRef.current = newState;
    setStateInternal(newState);
    syncSizes();
  }, [syncSizes]);

  // Cleanup on unmount
  useEffect(() => clearTimer, []);

  return {
    state,
    setState,
    undo,
    redo,
    canUndo: stackSizes.undo > 0 || burstPending,
    canRedo: stackSizes.redo > 0,
    replaceState,
  };
}
