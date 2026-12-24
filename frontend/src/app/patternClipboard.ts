/**
 * The copied work pattern (its type, days and hours, without its dates). Kept while the program is
 * open, so a pattern can also be pasted into another client.
 */
import { useSyncExternalStore } from 'react';
import { deepClone } from '../components/weekPanel/weekUtils';
import type { WorkPattern } from '../types';

export type PatternClip = Omit<WorkPattern, 'id' | 'start' | 'end' | 'snap_ids'>;

let clip: PatternClip | null = null;
const listeners = new Set<() => void>();

export function setPatternClip(pattern: WorkPattern) {
  const { id: _id, start: _start, end: _end, snap_ids: _snap, ...content } = deepClone(pattern);
  clip = content;
  listeners.forEach((l) => l());
}

export const getPatternClip = () => clip;

function subscribe(l: () => void) {
  listeners.add(l);
  return () => listeners.delete(l);
}

export const usePatternClip = () => useSyncExternalStore(subscribe, getPatternClip);
